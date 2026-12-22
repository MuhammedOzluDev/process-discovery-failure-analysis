"""
Central configuration for the PDC 2025 discovery/evaluation pipeline.
Keep all paths and run-parameters here so scripts stay portable.
"""
import os

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
TRAINING_LOGS_DIR = os.path.join(DATA_DIR, "Training_Logs")
MODELS_DIR = os.path.join(DATA_DIR, "Models")
GROUND_TRUTH_DIR = os.path.join(DATA_DIR, "Ground_Truth_Logs")
DATASET_MANIFEST = os.path.join(DATA_DIR, "dataset_manifest.csv")
MODEL_MANIFEST = os.path.join(DATA_DIR, "model_manifest.csv")

RESULTS_DIR = os.path.join(PROJECT_ROOT, "results")
DISCOVERED_MODELS_DIR = os.path.join(RESULTS_DIR, "discovered_models")
METRICS_CSV = os.path.join(RESULTS_DIR, "metrics.csv")
RUNTIME_CSV = os.path.join(RESULTS_DIR, "runtime.csv")
LOGS_DIR = os.path.join(RESULTS_DIR, "logs")
EXPERIMENT_INFO_JSON = os.path.join(RESULTS_DIR, "experiment_info.json")

# Which discovery algorithms to run this pass.
# v0.2 -> only inductive. Uncomment the rest once the inductive pass is
# verified end-to-end (this is intentional -- debug one algorithm at a time).
ACTIVE_ALGORITHMS = [
    "inductive",
    # "heuristic",
    # "alpha",
]

# "fast" = footprint-based fitness/precision -> bulk pipeline.
# "deep" = token-based-replay -> reserved for Faz 3B root-cause analysis on
# a handful of worst configs, run manually. NOT changed as part of this
# revision -- methodology stays footprint-based until reviewed separately.
METRIC_MODE = "fast"

# --------------------------------------------------------------------------
# FIXED per-(algorithm,log) wall-clock cap, enforced by the multiprocessing-
# based watchdog in pipeline.py (evaluate_one_with_watchdog: runs the pair
# in a separate process, terminates it if it's still alive past this many
# seconds). This value must NOT be changed between runs of the same
# experiment -- if it needs revisiting, that's a separate, explicit decision
# made after reviewing evidence, not an ad-hoc adjustment mid-run (this was
# violated earlier: 60 -> 20 -> 10 across one session, which made "how many
# logs timed out" threshold-dependent and impossible to compare cleanly).
# Restored to a single fixed value per your instruction.
# --------------------------------------------------------------------------
PER_LOG_TIMEOUT_SECONDS = 60

# Debug mode: process only the first DEBUG_LOG_LIMIT logs (per algorithm)
# and print a per-metric runtime breakdown at the end. Use this to sanity
# check before ever launching the full 288-log run.
DEBUG_MODE = False
DEBUG_LOG_LIMIT = 10

# Not used anywhere yet (no sampling/shuffling happens in the pipeline
# today). Reserved for when few-traces subsampling (Faz 2/3) is added --
# seed both stdlib random and numpy with this value at that point so
# subsampled runs are reproducible.
RANDOM_SEED = 42

# metrics.csv: ONE row per (algorithm, log) attempt, always -- success,
# failure, or timeout. Metric columns are empty/NaN when status != "ok".
# status/error/timeout/completed make failures visible in metrics.csv
# itself, instead of only in runtime.csv.
METRICS_FIELDS = [
    "algorithm",
    "attempt_number",  # 1, 2, 3... per (algorithm, filename); lets you see
                        # e.g. "fail, fail, ok" across repeated retries.
    "config",
    "noise_status",
    "metric_mode",
    "status",       # "ok" or "fail"
    "error",        # exception message, empty if ok
    "timeout",      # True if the failure was specifically a timeout
    "completed",    # True if status == "ok"
    "fitness",
    "precision",
    "generalization",
    "simplicity",
    "f1",
    "runtime_discovery",
    "runtime_conformance",
    "time_fitness",
    "time_precision",
    "time_generalization",
    "time_simplicity",
    "discovered_places",
    "discovered_transitions",
]

RUNTIME_FIELDS = [
    "algorithm",
    "log",
    "discovery_time",
    "evaluation_time",
    "status",
    "error",
]
