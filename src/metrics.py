"""
Two metric tiers (methodology unchanged from prior review):

FAST (footprint-based) -- used by the bulk pipeline (288 logs x N algorithms).
    This is what populates results/metrics.csv. STILL footprints, per your
    instruction not to switch metrics.

DEEP (token-based-replay) -- kept for a later, separate, manually-run
    root-cause pass. Not used by the current pipeline.

Instrumentation added in this revision: every PM4Py call is wrapped by
_timed_call(), which prints "running <name>" BEFORE the call and
"finished <name>" AFTER. If the watchdog terminates the worker process
mid-call (pipeline.py's evaluate_one_with_watchdog, multiprocessing-based),
the last line in the log is "running X" with no matching "finished X" --
that is how you identify exactly which PM4Py function was hanging.
LAST_METRIC_STARTED also holds this same information as a plain variable
so the caller (pipeline.py) can read it programmatically right after
catching a timeout, without having to parse stdout.
"""
import time
import pm4py

# Updated (not reset) by _timed_call() right before each PM4Py call starts.
# If a timeout interrupts execution, this still holds the name of whatever
# was running at the moment of interruption.
LAST_METRIC_STARTED = None

# Optional: set by the worker process (pipeline.py) to a multiprocessing.Queue
# so the PARENT process can see live progress ("which metric is running right
# now") even though the actual computation happens in a separate process.
# None by default -- purely additive, does not change any computation.
PROGRESS_QUEUE = None


def _timed_call(label, fn, *args, **kwargs):
    global LAST_METRIC_STARTED
    LAST_METRIC_STARTED = label
    print(f"[metrics] running {label} ...", flush=True)
    if PROGRESS_QUEUE is not None:
        try:
            PROGRESS_QUEUE.put(("progress", label))
        except Exception:
            pass
    t0 = time.time()
    result = fn(*args, **kwargs)
    dt = time.time() - t0
    print(f"[metrics] finished {label} in {dt:.3f}s", flush=True)
    return result, dt


# ---------------------------------------------------------------- FAST ----
def compute_fitness_fast(log, net, im, fm):
    result, dt = _timed_call("fitness_footprints", pm4py.fitness_footprints, log, net, im, fm)
    return result.get("log_fitness"), dt


def compute_precision_fast(log, net, im, fm):
    result, dt = _timed_call("precision_footprints", pm4py.precision_footprints, log, net, im, fm)
    return result, dt


# ---------------------------------------------------------------- DEEP ----
def compute_fitness_deep(log, net, im, fm):
    result, dt = _timed_call("fitness_token_based_replay", pm4py.fitness_token_based_replay, log, net, im, fm)
    return result.get("average_trace_fitness", result.get("log_fitness")), dt


def compute_precision_deep(log, net, im, fm):
    result, dt = _timed_call("precision_token_based_replay", pm4py.precision_token_based_replay, log, net, im, fm)
    return result, dt


# ------------------------------------------------------- SHARED (cheap) ----
def compute_generalization(log, net, im, fm):
    result, dt = _timed_call("generalization_tbr", pm4py.generalization_tbr, log, net, im, fm)
    return result, dt


def compute_simplicity(net, im, fm):
    result, dt = _timed_call("simplicity_petri_net", pm4py.simplicity_petri_net, net, im, fm)
    return result, dt


def compute_f1(fitness, precision):
    if fitness is None or precision is None:
        return None
    if (fitness + precision) == 0:
        return 0.0
    return 2 * fitness * precision / (fitness + precision)


def compute_all_metrics(log, net, im, fm, mode="fast"):
    """mode='fast' (default, bulk pipeline) or 'deep' (not used currently).
    Returns fitness/precision/generalization/simplicity/f1 plus a
    per-metric wall-clock time for each (time_fitness, time_precision,
    time_generalization, time_simplicity) -- needed for debug-mode
    reporting and for post-mortem timeout diagnosis."""
    if mode == "fast":
        fitness, time_fitness = compute_fitness_fast(log, net, im, fm)
        precision, time_precision = compute_precision_fast(log, net, im, fm)
    elif mode == "deep":
        fitness, time_fitness = compute_fitness_deep(log, net, im, fm)
        precision, time_precision = compute_precision_deep(log, net, im, fm)
    else:
        raise ValueError(f"Unknown mode: {mode}")

    generalization, time_generalization = compute_generalization(log, net, im, fm)
    simplicity, time_simplicity = compute_simplicity(net, im, fm)
    f1 = compute_f1(fitness, precision)

    return {
        "fitness": fitness,
        "precision": precision,
        "generalization": generalization,
        "simplicity": simplicity,
        "f1": f1,
        "time_fitness": round(time_fitness, 4),
        "time_precision": round(time_precision, 4),
        "time_generalization": round(time_generalization, 4),
        "time_simplicity": round(time_simplicity, 4),
    }
