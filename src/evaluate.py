"""
Runs discovery + evaluation for a single (algorithm, log) pair and returns
a fully-populated metrics row plus timing info.

Design note (unchanged): fitness/precision/generalization/simplicity are
computed by replaying the *training log itself* against the model
discovered from it. Cross-evaluation against the PDC test/base logs (the
contest's own classification-based scoring) is a separate, additive metric
reserved for later.
"""
import time
import pm4py

from src.discover import discover
from src.metrics import compute_all_metrics


def evaluate_one(algorithm, log_path, metric_mode="fast"):
    log = pm4py.read_xes(log_path, return_legacy_log_object=True)

    t0 = time.time()
    net, im, fm = discover(algorithm, log)
    runtime_discovery = time.time() - t0

    t1 = time.time()
    metrics = compute_all_metrics(log, net, im, fm, mode=metric_mode)
    runtime_conformance = time.time() - t1

    metrics["runtime_discovery"] = round(runtime_discovery, 4)
    metrics["runtime_conformance"] = round(runtime_conformance, 4)
    metrics["discovered_places"] = len(net.places)
    metrics["discovered_transitions"] = len(net.transitions)

    return metrics, net, im, fm
