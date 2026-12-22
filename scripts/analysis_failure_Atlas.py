"""
Failure Atlas — descriptive analysis of the completed PDC 2025 benchmark run.

Reads results/metrics.csv (append-only, may contain retries) and produces:
  - descriptive statistics tables (overall and grouped by construct / noise_status)
  - heatmaps (per-construct x noise_status, and full config x noise_status)
  - timeout frequency tables + timeout heatmap
  - distribution plots for every metric
  - a Pearson correlation matrix across metrics

No hypothesis testing, no ANOVA, no interpretation is performed here --
this script only produces measurements, tables, and figures.

Usage:
    python scripts/analysis_failure_atlas.py
    python scripts/analysis_failure_atlas.py --metrics_csv results/metrics.csv --output_dir results/analysis/failure_atlas
"""
import argparse
import os
import re

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CONSTRUCT_COLUMNS = [
    "A_long_term_dep",
    "B_loop",
    "C_or_construct",
    "D_routing_invisible",
    "E_optional_tasks",
    "F_duplicate_tasks",
]
METRICS = ["fitness", "precision", "generalization", "simplicity", "f1"]


def parse_args():
    p = argparse.ArgumentParser(description="Failure Atlas descriptive analysis")
    p.add_argument("--metrics_csv", default="results/metrics.csv",
                    help="Path to the append-only metrics.csv produced by pipeline.py")
    p.add_argument("--output_dir", default="results/analysis/failure_atlas",
                    help="Directory to write tables/ and figures/ into")
    return p.parse_args()


def load_latest(metrics_csv):
    """
    metrics.csv is append-only and may contain multiple attempts for the
    same (algorithm, _filename) pair (see attempt_number). For every
    analysis in this script we use only the LATEST attempt per pair --
    the same rule pipeline.py itself uses to decide what is "done".
    """
    df = pd.read_csv(metrics_csv)
    df["attempt_number"] = pd.to_numeric(df["attempt_number"], errors="coerce")
    df = df.sort_values("attempt_number")
    df_latest = df.groupby(["algorithm", "_filename"], as_index=False).tail(1)
    return df_latest.reset_index(drop=True)


def add_construct_columns(df):
    """config is a 6-character string 'ABCDEF' (see readme.txt). Split it
    into individual construct columns so they can be grouped on directly."""
    cfg = df["config"].astype(str).str.zfill(6)
    df = df.copy()
    df["A_long_term_dep"] = cfg.str[0]
    df["B_loop"] = cfg.str[1]
    df["C_or_construct"] = cfg.str[2]
    df["D_routing_invisible"] = cfg.str[3]
    df["E_optional_tasks"] = cfg.str[4]
    df["F_duplicate_tasks"] = cfg.str[5]
    return df


def coerce_numeric(df, columns):
    df = df.copy()
    for c in columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


# --------------------------------------------------------------------- #
# Descriptive statistics
# --------------------------------------------------------------------- #
def descriptive_stats_overall(df_ok, tables_dir):
    stats = df_ok[METRICS].describe().T
    stats.to_csv(os.path.join(tables_dir, "descriptive_stats_overall.csv"))
    return stats


def descriptive_by_group(df_ok, group_col, tables_dir):
    g = df_ok.groupby(group_col)[METRICS].agg(["mean", "std", "count", "min", "max"])
    g.to_csv(os.path.join(tables_dir, f"descriptive_by_{group_col}.csv"))
    return g


# --------------------------------------------------------------------- #
# Heatmaps: per-construct x noise_status, one figure per metric (6 subplots)
# --------------------------------------------------------------------- #
def heatmap_by_construct(df_ok, figures_dir, tables_dir):
    for metric in METRICS:
        fig, axes = plt.subplots(2, 3, figsize=(18, 10))
        for ax, construct in zip(axes.flat, CONSTRUCT_COLUMNS):
            pivot = df_ok.pivot_table(index=construct, columns="noise_status",
                                       values=metric, aggfunc="mean")
            pivot.to_csv(os.path.join(tables_dir, f"pivot_{construct}_by_noise_{metric}.csv"))
            im = ax.imshow(pivot.values, cmap="viridis", aspect="auto")
            ax.set_xticks(range(len(pivot.columns)))
            ax.set_xticklabels(pivot.columns, rotation=45, ha="right")
            ax.set_yticks(range(len(pivot.index)))
            ax.set_yticklabels(pivot.index)
            ax.set_title(construct)
            for i in range(pivot.shape[0]):
                for j in range(pivot.shape[1]):
                    val = pivot.values[i, j]
                    if not np.isnan(val):
                        ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                                color="white", fontsize=8)
            fig.colorbar(im, ax=ax, fraction=0.046)
        fig.suptitle(f"Mean {metric} by construct and noise_status")
        fig.tight_layout()
        fig.savefig(os.path.join(figures_dir, f"heatmap_construct_{metric}.png"), dpi=300)
        plt.close(fig)


# --------------------------------------------------------------------- #
# Heatmaps: full config x noise_status, one figure per metric
# --------------------------------------------------------------------- #
def heatmap_config_by_noise(df_ok, figures_dir, tables_dir):
    for metric in METRICS:
        pivot = df_ok.pivot_table(index="config", columns="noise_status",
                                   values=metric, aggfunc="mean")
        pivot = pivot.sort_index()
        pivot.to_csv(os.path.join(tables_dir, f"pivot_config_noise_{metric}.csv"))

        fig, ax = plt.subplots(figsize=(6, max(8, len(pivot) * 0.15)))
        im = ax.imshow(pivot.values, cmap="viridis", aspect="auto")
        ax.set_xticks(range(len(pivot.columns)))
        ax.set_xticklabels(pivot.columns, rotation=45, ha="right")
        ax.set_yticks(range(len(pivot.index)))
        ax.set_yticklabels(pivot.index, fontsize=5)
        ax.set_title(f"{metric} by config x noise_status")
        fig.colorbar(im, ax=ax)
        fig.tight_layout()
        fig.savefig(os.path.join(figures_dir, f"heatmap_config_noise_{metric}.png"), dpi=300)
        plt.close(fig)


# --------------------------------------------------------------------- #
# Timeout tables + heatmap
# --------------------------------------------------------------------- #
def extract_stuck_function(error_text):
    if not isinstance(error_text, str):
        return None
    m = re.search(r"stuck in:\s*([A-Za-z_]+)", error_text)
    return m.group(1) if m else None


def timeout_analysis(df_all, figures_dir, tables_dir):
    df_all = df_all.copy()
    df_all["is_timeout"] = df_all["timeout"].astype(str).str.lower().eq("true")

    for c in CONSTRUCT_COLUMNS:
        t = df_all.groupby(c)["is_timeout"].agg(["sum", "count"])
        t["rate"] = t["sum"] / t["count"]
        t.to_csv(os.path.join(tables_dir, f"timeout_rate_by_{c}.csv"))

    t_noise = df_all.groupby("noise_status")["is_timeout"].agg(["sum", "count"])
    t_noise["rate"] = t_noise["sum"] / t_noise["count"]
    t_noise.to_csv(os.path.join(tables_dir, "timeout_rate_by_noise_status.csv"))

    df_all["stuck_in"] = df_all["error"].apply(extract_stuck_function)
    stuck_counts = df_all[df_all["is_timeout"]]["stuck_in"].value_counts(dropna=False)
    stuck_counts.to_csv(os.path.join(tables_dir, "timeout_stuck_function_counts.csv"),
                         header=["count"])

    pivot = df_all.pivot_table(index="config", columns="noise_status",
                                values="is_timeout", aggfunc="max")
    pivot.to_csv(os.path.join(tables_dir, "timeout_table_config_noise.csv"))

    fig, ax = plt.subplots(figsize=(6, max(8, len(pivot) * 0.15)))
    im = ax.imshow(pivot.fillna(0).astype(int).values, cmap="Reds",
                    aspect="auto", vmin=0, vmax=1)
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels(pivot.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(pivot.index, fontsize=5)
    ax.set_title("Timeout occurrence (1 = timeout) by config x noise_status")
    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(os.path.join(figures_dir, "heatmap_timeout_config_noise.png"), dpi=300)
    plt.close(fig)


# --------------------------------------------------------------------- #
# Distribution plots
# --------------------------------------------------------------------- #
def distribution_plots(df_ok, figures_dir):
    for metric in METRICS:
        fig, ax = plt.subplots(figsize=(8, 5))
        for noise_val, sub in df_ok.groupby("noise_status"):
            ax.hist(sub[metric].dropna(), bins=20, alpha=0.5, label=str(noise_val))
        ax.set_title(f"Distribution of {metric} (ok runs only)")
        ax.set_xlabel(metric)
        ax.set_ylabel("count")
        ax.legend()
        fig.tight_layout()
        fig.savefig(os.path.join(figures_dir, f"distribution_{metric}.png"), dpi=300)
        plt.close(fig)


# --------------------------------------------------------------------- #
# Correlation matrix
# --------------------------------------------------------------------- #
def correlation_matrix(df_ok, figures_dir, tables_dir):
    corr = df_ok[METRICS].corr(method="pearson")
    corr.to_csv(os.path.join(tables_dir, "correlation_matrix.csv"))

    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(corr.values, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(METRICS)))
    ax.set_xticklabels(METRICS, rotation=45, ha="right")
    ax.set_yticks(range(len(METRICS)))
    ax.set_yticklabels(METRICS)
    for i in range(len(METRICS)):
        for j in range(len(METRICS)):
            ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center")
    fig.colorbar(im, ax=ax)
    ax.set_title("Pearson correlation matrix (ok runs only)")
    fig.tight_layout()
    fig.savefig(os.path.join(figures_dir, "correlation_matrix.png"), dpi=300)
    plt.close(fig)


def main():
    args = parse_args()
    tables_dir = os.path.join(args.output_dir, "tables")
    figures_dir = os.path.join(args.output_dir, "figures")
    os.makedirs(tables_dir, exist_ok=True)
    os.makedirs(figures_dir, exist_ok=True)

    df_all = load_latest(args.metrics_csv)
    df_all = add_construct_columns(df_all)

    df_ok = df_all[df_all["status"] == "ok"].copy()
    df_ok = coerce_numeric(df_ok, METRICS)

    descriptive_stats_overall(df_ok, tables_dir)
    for c in CONSTRUCT_COLUMNS:
        descriptive_by_group(df_ok, c, tables_dir)
    descriptive_by_group(df_ok, "noise_status", tables_dir)

    heatmap_by_construct(df_ok, figures_dir, tables_dir)
    heatmap_config_by_noise(df_ok, figures_dir, tables_dir)

    timeout_analysis(df_all, figures_dir, tables_dir)

    distribution_plots(df_ok, figures_dir)

    correlation_matrix(df_ok, figures_dir, tables_dir)

    df_all.to_csv(os.path.join(tables_dir, "metrics_latest_deduplicated.csv"), index=False)

    print(f"Done. ok runs: {len(df_ok)} | total distinct (algorithm, log) pairs: {len(df_all)}")
    print(f"Tables  -> {tables_dir}")
    print(f"Figures -> {figures_dir}")


if __name__ == "__main__":
    main()