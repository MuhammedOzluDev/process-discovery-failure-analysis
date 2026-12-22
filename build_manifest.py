import os
import csv
import xml.etree.ElementTree as ET
from collections import Counter

BASE = "/home/claude/pdc/extracted"
MODELS_DIR = os.path.join(BASE, "models")
TRAIN_DIR = os.path.join(BASE, "training")

CONSTRUCT_NAMES = {
    "A": "long_term_dependencies",
    "B": "loop",             # 0=no,1=simple,2=complex
    "C": "or_construct",
    "D": "routing_invisible",
    "E": "optional_tasks",
    "F": "duplicate_tasks",
}

NOISE_LABELS = {
    "00": "clean",
    "10": "noisy",
    "11": "noisy_preclassified",
}


def parse_pnml(path):
    tree = ET.parse(path)
    root = tree.getroot()
    places = root.findall(".//place")
    transitions = root.findall(".//transition")
    arcs = root.findall(".//arc")

    visible_labels = []
    invisible_count = 0
    for t in transitions:
        ts = t.find("toolspecific")
        activity = ts.get("activity") if ts is not None else None
        if activity == "$invisible$":
            invisible_count += 1
        else:
            name_el = t.find("name/text")
            label = name_el.text if name_el is not None and name_el.text else activity
            visible_labels.append(label)

    label_counts = Counter(visible_labels)
    duplicate_labels = {k: v for k, v in label_counts.items() if v > 1}
    num_duplicate_transitions = sum(v for v in duplicate_labels.values())

    return {
        "num_places": len(places),
        "num_transitions": len(transitions),
        "num_arcs": len(arcs),
        "num_invisible_transitions": invisible_count,
        "num_visible_transitions": len(visible_labels),
        "num_unique_visible_labels": len(label_counts),
        "num_duplicate_labels": len(duplicate_labels),
        "num_duplicate_transitions": num_duplicate_transitions,
        "invisible_ratio": round(invisible_count / len(transitions), 4) if transitions else 0,
        "duplicate_ratio": round(num_duplicate_transitions / len(transitions), 4) if transitions else 0,
    }


def parse_xes_log(path):
    tree = ET.parse(path)
    root = tree.getroot()
    traces = root.findall("trace")
    trace_count = len(traces)

    lengths = []
    variants = set()
    activity_counter = Counter()
    df_pairs = Counter()

    for tr in traces:
        events = tr.findall("event")
        seq = []
        for ev in events:
            name_el = ev.find('string[@key="concept:name"]')
            act = name_el.get("value") if name_el is not None else None
            seq.append(act)
            activity_counter[act] += 1
        lengths.append(len(seq))
        variants.add(tuple(seq))
        for i in range(len(seq) - 1):
            df_pairs[(seq[i], seq[i + 1])] += 1

    n_unique_acts = len(activity_counter)
    max_possible_pairs = n_unique_acts * n_unique_acts if n_unique_acts else 1
    dfg_density = round(len(df_pairs) / max_possible_pairs, 4) if max_possible_pairs else 0

    return {
        "trace_count": trace_count,
        "variant_count": len(variants),
        "avg_trace_length": round(sum(lengths) / len(lengths), 2) if lengths else 0,
        "num_unique_activities": n_unique_acts,
        "num_unique_df_pairs": len(df_pairs),
        "dfg_density": dfg_density,
    }


def main():
    # ---- Model-level manifest ----
    model_rows = []
    for fname in sorted(os.listdir(MODELS_DIR)):
        if not fname.endswith(".pnml"):
            continue
        config = fname.replace("pdc2025_", "").replace(".pnml", "")  # e.g. "121111"
        assert len(config) == 6, f"unexpected config length: {config}"
        A, B, C, D, E, F = config
        row = {
            "config": config,
            "A_long_term_dep": A,
            "B_loop": B,
            "C_or_construct": C,
            "D_routing_invisible": D,
            "E_optional_tasks": E,
            "F_duplicate_tasks": F,
        }
        row.update(parse_pnml(os.path.join(MODELS_DIR, fname)))
        model_rows.append(row)

    model_fields = list(model_rows[0].keys())
    with open("/home/claude/pdc/model_manifest.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=model_fields)
        writer.writeheader()
        writer.writerows(model_rows)

    model_lookup = {r["config"]: r for r in model_rows}

    # ---- Log-level manifest ----
    log_rows = []
    for fname in sorted(os.listdir(TRAIN_DIR)):
        if not fname.endswith(".xes"):
            continue
        full_config = fname.replace("pdc2025_", "").replace(".xes", "")  # e.g. "12111111"
        assert len(full_config) == 8, f"unexpected full config length: {full_config}"
        model_config = full_config[:6]
        gh = full_config[6:8]
        noise_label = NOISE_LABELS.get(gh, "unknown")

        row = {
            "filename": fname,
            "model_config": model_config,
            "gh_suffix": gh,
            "noise_status": noise_label,
        }
        model_info = model_lookup.get(model_config, {})
        for k in ["A_long_term_dep", "B_loop", "C_or_construct", "D_routing_invisible",
                  "E_optional_tasks", "F_duplicate_tasks", "num_places", "num_transitions",
                  "num_invisible_transitions", "invisible_ratio", "num_duplicate_labels",
                  "duplicate_ratio"]:
            row[k] = model_info.get(k)

        row.update(parse_xes_log(os.path.join(TRAIN_DIR, fname)))
        log_rows.append(row)

    log_fields = list(log_rows[0].keys())
    with open("/home/claude/pdc/dataset_manifest.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=log_fields)
        writer.writeheader()
        writer.writerows(log_rows)

    print(f"model_manifest.csv: {len(model_rows)} rows")
    print(f"dataset_manifest.csv: {len(log_rows)} rows")


if __name__ == "__main__":
    main()
