"""
Single entry point for the PDC 2025 discovery/evaluation pipeline.

    python pipeline.py            # full run over data/dataset_manifest.csv
    python pipeline.py --debug    # first config.DEBUG_LOG_LIMIT logs only,
                                   # plus a per-metric runtime breakdown

Writes results/metrics.csv and results/runtime.csv incrementally, and saves
each discovered net as PNML under results/discovered_models/<algorithm>/.

Golden rules:
- A single log's failure (exception OR timeout) is logged and skipped --
  the pipeline itself never calls exit() or raises past this file.
- metrics.csv is APPEND-ONLY. It is never rewritten or purged. Every
  attempt (first try or retry) adds a new row -- fail/timeout rows remain
  in the file permanently as historical record (e.g. "7 timeouts occurred
  in total" must be countable directly from the raw file).
- Resume logic is computed in memory: for each (algorithm, filename), look
  at its most recent row in file order; skip it only if that latest status
  is "ok". Anything whose latest status is "fail" (including timeouts) is
  retried. The CSV itself is never touched to implement this -- no row is
  ever deleted or rewritten.
- runtime.csv follows the same append-only philosophy (it always did).
- PER_LOG_TIMEOUT_SECONDS is fixed in config.py and is not touched here.
- The timeout mechanism is multiprocessing-based: each (algorithm, log)
  pair runs in its own OS process, which is hard-terminated
  (Process.terminate()) if it is still alive past the deadline. This works
  identically on Windows and Linux/macOS (the mp.get_context("spawn")
  context has the same semantics on all three).
"""
import csv
import json
import multiprocessing as mp
import os
import platform
import sys
import time
import traceback
from datetime import datetime, timezone
from queue import Empty

import pm4py

import config
from src.evaluate import evaluate_one
from src import metrics as metrics_module


class LogTimeoutError(Exception):
    pass


class WorkerCrashError(Exception):
    pass


def _worker(algorithm, log_path, metric_mode, result_queue):
    """Runs in a separate process (spawned, so this is Windows-safe too).
    Reports live progress via result_queue (see metrics.PROGRESS_QUEUE),
    then puts exactly one final ("ok", ...) or ("error", ...) message."""
    metrics_module.PROGRESS_QUEUE = result_queue
    try:
        metrics, net, im, fm = evaluate_one(algorithm, log_path, metric_mode=metric_mode)
        result_queue.put(("ok", metrics, net, im, fm))
    except Exception as e:  # noqa: BLE001 - report it back to the parent, don't crash silently
        result_queue.put(("error", type(e).__name__, str(e), traceback.format_exc()))


def evaluate_one_with_watchdog(algorithm, log_path, metric_mode):
    """
    Cross-platform per-pair timeout: each (algorithm, log) pair runs in its
    own OS process (spawned via multiprocessing, not a signal-based timer),
    so the same code path works on Windows, Linux, and macOS. The parent
    process polls the worker's progress queue and hard-terminates it with
    Process.terminate() if it is still alive past the deadline. Termination
    of a separate process works the same way on every OS; a signal- or
    thread-based timeout would not (no SIGALRM on Windows, and a thread
    cannot forcibly stop a hung/blocking call in another thread).
    """
    ctx = mp.get_context("spawn")  # spawn = same semantics on Linux/macOS/Windows
    q = ctx.Queue()
    p = ctx.Process(target=_worker, args=(algorithm, log_path, metric_mode, q))
    p.start()

    deadline = time.time() + config.PER_LOG_TIMEOUT_SECONDS
    last_progress = None
    final = None

    while final is None:
        remaining = deadline - time.time()
        if remaining <= 0:
            break
        try:
            item = q.get(timeout=min(0.2, remaining))
        except Empty:
            item = None

        if item is not None:
            if item[0] == "progress":
                last_progress = item[1]
            else:
                final = item
                break

        if not p.is_alive() and final is None:
            # Process ended (crash/segfault) without a final message.
            # Drain anything left in the queue, then stop waiting.
            try:
                while True:
                    item = q.get_nowait()
                    if item[0] == "progress":
                        last_progress = item[1]
                    else:
                        final = item
            except Empty:
                pass
            break

    if final is None:
        # Timed out or crashed without a result.
        if p.is_alive():
            p.terminate()
            p.join(5)
        if p.exitcode is None or p.exitcode < 0:
            raise LogTimeoutError(
                f"exceeded {config.PER_LOG_TIMEOUT_SECONDS}s wall-clock limit "
                f"(stuck in: {last_progress})"
            )
        raise WorkerCrashError(
            f"worker process exited with code {p.exitcode} without a result "
            f"(stuck in: {last_progress})"
        )

    p.join(5)
    status = final[0]
    if status == "error":
        _, exc_type, exc_msg, _tb = final
        raise RuntimeError(f"{exc_type}: {exc_msg} (in worker process)")

    _, metrics, net, im, fm = final
    return metrics, net, im, fm


def load_manifest():
    with open(config.DATASET_MANIFEST, newline="") as f:
        return list(csv.DictReader(f))


def write_experiment_info():
    info = {
        "pm4py_version": pm4py.__version__,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "metric_mode": config.METRIC_MODE,
        "per_log_timeout_seconds": config.PER_LOG_TIMEOUT_SECONDS,
        "active_algorithms": config.ACTIVE_ALGORITHMS,
        "random_seed": config.RANDOM_SEED,
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    with open(config.EXPERIMENT_INFO_JSON, "w") as f:
        json.dump(info, f, indent=2)
    return info


def load_resume_state(path):
    """
    Append-only resume: metrics.csv is READ but never rewritten or purged.
    Returns (done_keys, attempt_counts):
      - done_keys: (algorithm, filename) pairs whose LATEST row has
        status == "ok" -- these are skipped.
      - attempt_counts: (algorithm, filename) -> how many rows already
        exist for it, so a retry continues the attempt_number sequence
        (e.g. 3 prior fail rows -> the next attempt is attempt_number=4)
        instead of restarting at 1 and colliding with history.
    """
    done_keys = set()
    attempt_counts = {}
    if not os.path.exists(path):
        return done_keys, attempt_counts
    latest_status = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            key = (row["algorithm"], row.get("_filename", ""))
            latest_status[key] = row.get("status")
            attempt_counts[key] = attempt_counts.get(key, 0) + 1
    done_keys = {key for key, status in latest_status.items() if status == "ok"}
    return done_keys, attempt_counts


def open_writer_append(path, fieldnames):
    f = open(path, "a", newline="")
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    return f, writer


def nan_row(fieldnames):
    return {k: "" for k in fieldnames}


def main():
    debug = "--debug" in sys.argv or config.DEBUG_MODE

    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    os.makedirs(config.LOGS_DIR, exist_ok=True)
    for algo in config.ACTIVE_ALGORITHMS:
        os.makedirs(os.path.join(config.DISCOVERED_MODELS_DIR, algo), exist_ok=True)

    exp_info = write_experiment_info()
    print(f"[experiment_info] {exp_info}\n")

    manifest_rows = load_manifest()
    if debug:
        manifest_rows = manifest_rows[: config.DEBUG_LOG_LIMIT]
        print(f"[DEBUG MODE] limited to first {len(manifest_rows)} logs\n")

    metrics_fieldnames = ["_filename"] + config.METRICS_FIELDS
    done_keys, attempt_counts = load_resume_state(config.METRICS_CSV)

    # metrics.csv is append-only: never rewritten, never purged. We only add
    # a header if the file doesn't exist yet.
    is_new = not os.path.exists(config.METRICS_CSV)
    metrics_f = open(config.METRICS_CSV, "a", newline="")
    metrics_writer = csv.DictWriter(metrics_f, fieldnames=metrics_fieldnames)
    if is_new:
        metrics_writer.writeheader()

    # runtime.csv stays a full append-only audit trail of every attempt ever
    # made (including repeated retries) -- not purged.
    runtime_is_new = not os.path.exists(config.RUNTIME_CSV)
    runtime_f = open(config.RUNTIME_CSV, "a", newline="")
    runtime_writer = csv.DictWriter(runtime_f, fieldnames=config.RUNTIME_FIELDS)
    if runtime_is_new:
        runtime_writer.writeheader()

    total = len(manifest_rows) * len(config.ACTIVE_ALGORITHMS)
    done = 0
    t_start = time.time()
    debug_timings = []

    for algorithm in config.ACTIVE_ALGORITHMS:
        for row in manifest_rows:
            filename = row["filename"]
            done += 1

            if (algorithm, filename) in done_keys:
                print(f"[{done}/{total}] SKIP (already ok) {algorithm} / {filename}")
                continue

            log_path = os.path.join(config.TRAINING_LOGS_DIR, filename)
            key = (algorithm, filename)
            attempt_number = attempt_counts.get(key, 0) + 1

            out_row = nan_row(config.METRICS_FIELDS)
            out_row["algorithm"] = algorithm
            out_row["attempt_number"] = attempt_number
            out_row["config"] = row["model_config"]
            out_row["noise_status"] = row["noise_status"]
            out_row["metric_mode"] = config.METRIC_MODE

            discovery_time = None
            eval_time = None
            status = "ok"
            error_msg = ""
            is_timeout = False

            try:
                metrics, net, im, fm = evaluate_one_with_watchdog(algorithm, log_path, config.METRIC_MODE)

                out_pnml = os.path.join(
                    config.DISCOVERED_MODELS_DIR, algorithm,
                    filename.replace(".xes", ".pnml"),
                )
                pm4py.write_pnml(net, im, fm, out_pnml)

                out_row.update({
                    "status": "ok",
                    "error": "",
                    "timeout": False,
                    "completed": True,
                    "fitness": metrics["fitness"],
                    "precision": metrics["precision"],
                    "generalization": metrics["generalization"],
                    "simplicity": metrics["simplicity"],
                    "f1": metrics["f1"],
                    "runtime_discovery": metrics["runtime_discovery"],
                    "runtime_conformance": metrics["runtime_conformance"],
                    "time_fitness": metrics["time_fitness"],
                    "time_precision": metrics["time_precision"],
                    "time_generalization": metrics["time_generalization"],
                    "time_simplicity": metrics["time_simplicity"],
                    "discovered_places": metrics["discovered_places"],
                    "discovered_transitions": metrics["discovered_transitions"],
                })

                discovery_time = metrics["runtime_discovery"]
                eval_time = metrics["runtime_conformance"]

                if debug:
                    debug_timings.append({
                        "log": filename,
                        "discovery": metrics["runtime_discovery"],
                        "fitness": metrics["time_fitness"],
                        "precision": metrics["time_precision"],
                        "generalization": metrics["time_generalization"],
                        "simplicity": metrics["time_simplicity"],
                    })

                print(f"[{done}/{total}] OK   {algorithm} / {filename} "
                      f"(fit={metrics['fitness']:.3f} prec={metrics['precision']:.3f})")

            except Exception as e:  # noqa: BLE001 - never let one log kill the run
                status = "fail"
                is_timeout = isinstance(e, LogTimeoutError)
                error_msg = f"{type(e).__name__}: {e}"

                out_row.update({
                    "status": "fail",
                    "error": error_msg,
                    "timeout": is_timeout,
                    "completed": False,
                })

                print(f"[{done}/{total}] FAIL {algorithm} / {filename} -> {error_msg}")
                with open(os.path.join(config.LOGS_DIR, "errors.log"), "a") as errf:
                    errf.write(f"=== {algorithm} / {filename} ===\n")
                    errf.write(traceback.format_exc())
                    errf.write("\n")

            out_row["_filename"] = filename
            metrics_writer.writerow(out_row)
            metrics_f.flush()
            attempt_counts[key] = attempt_number

            runtime_writer.writerow({
                "algorithm": algorithm,
                "log": filename,
                "discovery_time": discovery_time,
                "evaluation_time": eval_time,
                "status": status,
                "error": error_msg,
            })
            runtime_f.flush()

    metrics_f.close()
    runtime_f.close()

    elapsed = time.time() - t_start
    print(f"\nDone. {done} (algorithm, log) pairs processed in {elapsed:.1f}s.")
    print(f"metrics  -> {config.METRICS_CSV}")
    print(f"runtime  -> {config.RUNTIME_CSV}")
    print(f"info     -> {config.EXPERIMENT_INFO_JSON}")

    if debug and debug_timings:
        print("\n[DEBUG MODE] per-metric runtime breakdown:")
        header = f"{'log':<28}{'discovery':>10}{'fitness':>10}{'precision':>10}{'general.':>10}{'simpl.':>10}"
        print(header)
        print("-" * len(header))
        for t in debug_timings:
            print(f"{t['log']:<28}{t['discovery']:>10.3f}{t['fitness']:>10.3f}"
                  f"{t['precision']:>10.3f}{t['generalization']:>10.3f}{t['simplicity']:>10.3f}")
        n = len(debug_timings)
        avg = lambda key: sum(t[key] for t in debug_timings) / n  # noqa: E731
        print("-" * len(header))
        print(f"{'AVERAGE':<28}{avg('discovery'):>10.3f}{avg('fitness'):>10.3f}"
              f"{avg('precision'):>10.3f}{avg('generalization'):>10.3f}{avg('simplicity'):>10.3f}")


if __name__ == "__main__":
    main()
