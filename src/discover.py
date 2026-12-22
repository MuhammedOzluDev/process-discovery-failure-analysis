"""
Discovery algorithm registry.

Each function takes a pm4py event log and returns (net, initial_marking,
final_marking). Keeping these as small, independent functions means adding
a new miner later is a one-function change, not a pipeline rewrite.
"""
import pm4py


def discover_inductive(log):
    net, im, fm = pm4py.discover_petri_net_inductive(log)
    return net, im, fm


def discover_heuristic(log):
    net, im, fm = pm4py.discover_petri_net_heuristics(log)
    return net, im, fm


def discover_alpha(log):
    net, im, fm = pm4py.discover_petri_net_alpha(log)
    return net, im, fm


ALGORITHM_REGISTRY = {
    "inductive": discover_inductive,
    "heuristic": discover_heuristic,
    "alpha": discover_alpha,
}


def discover(algorithm_name, log):
    """Dispatch to the right miner. Raises KeyError for unknown names --
    the caller (pipeline.py) is responsible for catching and logging."""
    if algorithm_name not in ALGORITHM_REGISTRY:
        raise ValueError(f"Unknown algorithm: {algorithm_name}")
    return ALGORITHM_REGISTRY[algorithm_name](log)
