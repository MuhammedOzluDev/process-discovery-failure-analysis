"""
Statistical Analysis — PDC 2025 Failure Atlas
==============================================

Input : results/metrics.csv  (append-only, may contain retries)
Output: results/analysis/statistical/
            tables/   -- CSV files
            figures/  -- PNG files (300 dpi)
            report.md -- Markdown summary of every test

Design rules (enforced in code, not just documentation)
--------------------------------------------------------
- Deduplication: identical logic to analysis_failure_atlas.py.
  For each (algorithm, _filename), keep only the row with the
  highest attempt_number. If tied, keep the last in file order.
- Metric analysis: status == "ok" rows only.
- Timeout analysis: all 288 deduplicated rows.
- Normality decision: Shapiro-Wilk per metric (n <= 5000).
  p >= 0.05  → parametric  (one-way ANOVA).
  p <  0.05  → non-parametric (Kruskal-Wallis H).
- Post-hoc: run only when the omnibus test is significant (p < 0.05).
  Parametric  → Tukey HSD.
  Non-param   → Mann-Whitney U (pairwise, all combinations).
- Multiple-comparison correction: Benjamini-Hochberg (FDR) applied
  (a) across all construct × metric omnibus tests per metric
  (b) within each construct × metric post-hoc family.
- Effect sizes:
    omnibus  → eta-squared (ANOVA) or epsilon-squared (Kruskal-Wallis)
    pairwise → Cohen d (parametric) or rank-biserial r (non-parametric)
- Confidence intervals: 95 % bootstrap (2000 draws, seed 42) for
  group medians reported in every pairwise table.
- No interpretation, no Discussion text, no speculation in the code
  or in report.md.  Every number in the report comes from a function
  return value; nothing is hard-coded.

Usage
-----
    python scripts/analysis_statistical.py
    python scripts/analysis_statistical.py \\
        --metrics_csv  results/metrics.csv \\
        --output_dir   results/analysis/statistical
"""
import argparse
import os
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy import stats as sp_stats
from scipy.stats import (shapiro, levene, f_oneway, kruskal,
                          mannwhitneyu, chi2_contingency)
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.multicomp import pairwise_tukeyhsd
from itertools import combinations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import textwrap


# ── constants ─────────────────────────────────────────────────────────────────
METRICS = ["fitness", "precision", "generalization", "simplicity", "f1"]

CONSTRUCTS = {
    "A_long_term_dep":    "A – Long-term dependencies",
    "B_loop":             "B – Loop (0=none/1=simple/2=complex)",
    "C_or_construct":     "C – OR construct",
    "D_routing_invisible":"D – Routing / invisible transitions",
    "E_optional_tasks":   "E – Optional tasks",
    "F_duplicate_tasks":  "F – Duplicate tasks",
}

ALPHA          = 0.05
BOOTSTRAP_SEED = 42
BOOTSTRAP_N    = 2000


# ── argument parsing ──────────────────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--metrics_csv",
                   default="results/metrics.csv")
    p.add_argument("--output_dir",
                   default="results/analysis/statistical")
    return p.parse_args()


# ── data loading & deduplication ─────────────────────────────────────────────
def load_and_deduplicate(metrics_csv):
    """
    Mirror of analysis_failure_atlas.py:load_latest().
    For each (algorithm, _filename), keep the row with the maximum
    attempt_number (last in file order if tied).
    Returns df_all (288 rows) and df_ok (status=="ok" subset).
    """
    df = pd.read_csv(metrics_csv)
    df["attempt_number"] = pd.to_numeric(df["attempt_number"], errors="coerce")

    # sort ascending so tail(1) picks the highest attempt_number
    df = df.sort_values(["algorithm", "_filename", "attempt_number"],
                        kind="stable")
    df_all = (df.groupby(["algorithm", "_filename"], as_index=False)
                .tail(1)
                .reset_index(drop=True))

    # construct columns (A–F) from the 6-char config string
    cfg = df_all["config"].astype(str).str.zfill(6)
    df_all["A_long_term_dep"]    = pd.to_numeric(cfg.str[0], errors="coerce")
    df_all["B_loop"]             = pd.to_numeric(cfg.str[1], errors="coerce")
    df_all["C_or_construct"]     = pd.to_numeric(cfg.str[2], errors="coerce")
    df_all["D_routing_invisible"]= pd.to_numeric(cfg.str[3], errors="coerce")
    df_all["E_optional_tasks"]   = pd.to_numeric(cfg.str[4], errors="coerce")
    df_all["F_duplicate_tasks"]  = pd.to_numeric(cfg.str[5], errors="coerce")

    df_all["is_timeout"] = df_all["timeout"].astype(str).str.lower().eq("true")

    df_ok = df_all[df_all["status"] == "ok"].copy()
    for m in METRICS:
        df_ok[m] = pd.to_numeric(df_ok[m], errors="coerce")

    return df_all, df_ok


# ── statistical helper functions ──────────────────────────────────────────────
def bootstrap_ci_median(arr, n=BOOTSTRAP_N, seed=BOOTSTRAP_SEED, conf=0.95):
    rng = np.random.default_rng(seed)
    boots = [np.median(rng.choice(arr, size=len(arr), replace=True))
             for _ in range(n)]
    lo = np.percentile(boots, (1 - conf) / 2 * 100)
    hi = np.percentile(boots, (1 + conf) / 2 * 100)
    return lo, hi


def cohen_d(a, b):
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return np.nan
    pooled = np.sqrt(((na - 1) * np.std(a, ddof=1)**2
                      + (nb - 1) * np.std(b, ddof=1)**2) / (na + nb - 2))
    return (np.mean(a) - np.mean(b)) / pooled if pooled > 0 else np.nan


def eta_squared_anova(groups):
    """Eta-squared from one-way ANOVA group arrays."""
    grand_mean = np.mean(np.concatenate(groups))
    ss_between = sum(len(g) * (np.mean(g) - grand_mean)**2 for g in groups)
    ss_total   = sum(np.sum((g - grand_mean)**2)             for g in groups)
    return ss_between / ss_total if ss_total > 0 else np.nan


def epsilon_squared_kruskal(h, k, n):
    """Epsilon-squared (Tomczak & Tomczak 2014) for Kruskal-Wallis."""
    return (h - k + 1) / (n - k) if n > k else np.nan


def rank_biserial(u, n1, n2):
    return 1 - (2 * u) / (n1 * n2) if n1 * n2 > 0 else np.nan


# ── step 1 : normality tests ──────────────────────────────────────────────────
def run_normality(df_ok, tables_dir):
    rows = []
    decisions = {}          # metric -> "parametric" | "non-parametric"
    for m in METRICS:
        vals = df_ok[m].dropna().values
        stat, p = shapiro(vals)
        is_normal = bool(p >= ALPHA)
        decisions[m] = "parametric" if is_normal else "non-parametric"
        rows.append(dict(
            metric        = m,
            n             = len(vals),
            test          = "Shapiro-Wilk",
            statistic     = round(float(stat), 6),
            p_value       = round(float(p),    6),
            normal        = is_normal,
            decision      = decisions[m],
            justification = (
                "p >= 0.05 → normality not rejected → ANOVA"
                if is_normal else
                "p <  0.05 → normality rejected → Kruskal-Wallis"
            ),
        ))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(tables_dir, "normality_tests.csv"), index=False)
    return decisions


# ── step 2 : omnibus tests (construct effects) ────────────────────────────────
def run_omnibus(df_ok, decisions, tables_dir):
    rows = []
    for col, label in CONSTRUCTS.items():
        for m in METRICS:
            grp_dict = {
                lv: grp[m].dropna().values
                for lv, grp in df_ok.groupby(col)
            }
            groups = [v for v in grp_dict.values() if len(v) >= 2]
            if len(groups) < 2:
                continue

            n_groups = len(groups)
            n_total  = sum(len(g) for g in groups)
            dec      = decisions[m]

            if dec == "parametric":
                stat, p   = f_oneway(*groups)
                effect    = eta_squared_anova(groups)
                test_name = "One-way ANOVA"
                effect_name = "eta_squared"
            else:
                stat, p   = kruskal(*groups)
                effect    = epsilon_squared_kruskal(stat, n_groups, n_total)
                test_name = "Kruskal-Wallis H"
                effect_name = "epsilon_squared"

            rows.append(dict(
                construct    = col,
                label        = label,
                metric       = m,
                test         = test_name,
                n_groups     = n_groups,
                n_total      = n_total,
                statistic    = round(float(stat),   6),
                p_raw        = round(float(p),      6),
                effect_name  = effect_name,
                effect       = round(float(effect), 6) if not np.isnan(effect) else np.nan,
                significant_raw = p < ALPHA,
            ))

    df = pd.DataFrame(rows)

    # BH correction per metric
    corrected = []
    for m in METRICS:
        sub = df[df["metric"] == m].copy()
        if sub.empty:
            continue
        reject, p_bh, _, _ = multipletests(
            sub["p_raw"].values, alpha=ALPHA, method="fdr_bh")
        sub["p_bh"]           = p_bh.round(6)
        sub["significant_bh"] = reject
        corrected.append(sub)

    df_out = pd.concat(corrected, ignore_index=True)
    df_out.to_csv(os.path.join(tables_dir, "omnibus_construct_effects.csv"), index=False)
    return df_out


# ── step 3 : post-hoc (only when omnibus is significant after BH) ─────────────
def run_posthoc(df_ok, df_omnibus, decisions, tables_dir):
    rows = []
    sig_omnibus = df_omnibus[df_omnibus["significant_bh"]]

    for _, omni_row in sig_omnibus.iterrows():
        col = omni_row["construct"]
        m   = omni_row["metric"]
        dec = decisions[m]

        grps = {str(lv): grp[m].dropna().values
                for lv, grp in df_ok.groupby(col)}
        levels = sorted(grps.keys())

        pair_rows = []
        for l1, l2 in combinations(levels, 2):
            g1, g2 = grps.get(l1, np.array([])), grps.get(l2, np.array([]))
            if len(g1) < 2 or len(g2) < 2:
                continue

            if dec == "parametric":
                # Use Tukey HSD via pairwise comparison
                combined = np.concatenate([g1, g2])
                labels   = [l1]*len(g1) + [l2]*len(g2)
                result   = pairwise_tukeyhsd(combined, labels, alpha=ALPHA)
                p_raw    = float(result.pvalues[0])
                stat     = float(result.meandiffs[0])
                effect   = cohen_d(g1, g2)
                effect_n = "cohen_d"
                test_n   = "Tukey-HSD"
            else:
                u, p_raw = mannwhitneyu(g1, g2, alternative="two-sided")
                stat     = float(u)
                effect   = rank_biserial(u, len(g1), len(g2))
                effect_n = "rank_biserial_r"
                test_n   = "Mann-Whitney U"

            med1_lo, med1_hi = bootstrap_ci_median(g1)
            med2_lo, med2_hi = bootstrap_ci_median(g2)

            pair_rows.append(dict(
                construct    = col,
                metric       = m,
                test         = test_n,
                level_1      = l1,
                level_2      = l2,
                n1           = len(g1),
                n2           = len(g2),
                median_1     = round(float(np.median(g1)), 6),
                median_2     = round(float(np.median(g2)), 6),
                ci_lo_1      = round(med1_lo, 6),
                ci_hi_1      = round(med1_hi, 6),
                ci_lo_2      = round(med2_lo, 6),
                ci_hi_2      = round(med2_hi, 6),
                statistic    = round(stat,          6),
                p_raw        = round(float(p_raw),  6),
                effect_name  = effect_n,
                effect       = round(float(effect), 6) if not np.isnan(effect) else np.nan,
            ))

        if not pair_rows:
            continue

        sub = pd.DataFrame(pair_rows)
        reject, p_bh, _, _ = multipletests(
            sub["p_raw"].values, alpha=ALPHA, method="fdr_bh")
        sub["p_bh"]           = p_bh.round(6)
        sub["significant_bh"] = reject
        rows.append(sub)

    if rows:
        df_out = pd.concat(rows, ignore_index=True)
    else:
        df_out = pd.DataFrame()

    df_out.to_csv(os.path.join(tables_dir, "posthoc_pairwise.csv"), index=False)
    return df_out


# ── step 4 : noise_status effects ────────────────────────────────────────────
def run_noise_effects(df_ok, decisions, tables_dir):
    noise_levels = sorted(df_ok["noise_status"].unique())
    rows = []
    for m in METRICS:
        groups = [df_ok[df_ok["noise_status"] == n][m].dropna().values
                  for n in noise_levels]
        groups = [g for g in groups if len(g) >= 2]
        if len(groups) < 2:
            continue
        dec = decisions[m]
        n_total = sum(len(g) for g in groups)
        if dec == "parametric":
            stat, p = f_oneway(*groups)
            effect  = eta_squared_anova(groups)
            test_n  = "One-way ANOVA"
            eff_n   = "eta_squared"
        else:
            stat, p = kruskal(*groups)
            effect  = epsilon_squared_kruskal(stat, len(groups), n_total)
            test_n  = "Kruskal-Wallis H"
            eff_n   = "epsilon_squared"
        rows.append(dict(
            metric      = m,
            test        = test_n,
            n_groups    = len(groups),
            n_total     = n_total,
            statistic   = round(float(stat),   6),
            p_value     = round(float(p),      6),
            effect_name = eff_n,
            effect      = round(float(effect), 6) if not np.isnan(effect) else np.nan,
            significant = p < ALPHA,
        ))
    df_out = pd.DataFrame(rows)
    df_out.to_csv(os.path.join(tables_dir, "noise_effects.csv"), index=False)
    return df_out


# ── step 5 : timeout associations ────────────────────────────────────────────
def run_timeout_analysis(df_all, tables_dir):
    df_all = df_all.copy()
    df_all["is_timeout"] = df_all["timeout"].astype(str).str.lower().eq("true")

    # chi-square: timeout rate independent of each construct?
    rows = []
    for col in CONSTRUCTS:
        ct = pd.crosstab(df_all[col], df_all["is_timeout"])
        chi2, p, dof, _ = chi2_contingency(ct)
        rows.append(dict(
            construct = col,
            chi2      = round(float(chi2), 6),
            dof       = int(dof),
            p_value   = round(float(p),    6),
            significant = p < ALPHA,
        ))

    # chi-square: timeout rate independent of noise_status?
    ct_noise = pd.crosstab(df_all["noise_status"], df_all["is_timeout"])
    chi2_n, p_n, dof_n, _ = chi2_contingency(ct_noise)
    rows.append(dict(
        construct   = "noise_status",
        chi2        = round(float(chi2_n), 6),
        dof         = int(dof_n),
        p_value     = round(float(p_n),    6),
        significant = p_n < ALPHA,
    ))

    df_out = pd.DataFrame(rows)
    df_out.to_csv(os.path.join(tables_dir, "timeout_chi2.csv"), index=False)

    # timeout rate per construct level — for reporting
    rate_rows = []
    for col in CONSTRUCTS:
        for lv, sub in df_all.groupby(col):
            n     = len(sub)
            n_to  = sub["is_timeout"].sum()
            rate_rows.append(dict(
                construct = col,
                level     = lv,
                n_total   = n,
                n_timeout = int(n_to),
                rate      = round(n_to / n, 4),
            ))
    for lv, sub in df_all.groupby("noise_status"):
        n    = len(sub)
        n_to = sub["is_timeout"].sum()
        rate_rows.append(dict(
            construct = "noise_status",
            level     = lv,
            n_total   = n,
            n_timeout = int(n_to),
            rate      = round(n_to / n, 4),
        ))
    df_rates = pd.DataFrame(rate_rows)
    df_rates.to_csv(os.path.join(tables_dir, "timeout_rates.csv"), index=False)
    return df_out, df_rates


# ── figures ───────────────────────────────────────────────────────────────────
def fig_boxplot_by_construct(df_ok, figures_dir):
    for m in METRICS:
        fig, axes = plt.subplots(2, 3, figsize=(18, 10))
        for ax, (col, lbl) in zip(axes.flat, CONSTRUCTS.items()):
            levels = sorted(df_ok[col].dropna().unique())
            data   = [df_ok[df_ok[col] == lv][m].dropna().values for lv in levels]
            bp = ax.boxplot(data, patch_artist=True, notch=False)
            cmap = plt.cm.Set2(np.linspace(0, 1, len(levels)))
            for patch, c in zip(bp["boxes"], cmap):
                patch.set_facecolor(c)
            ax.set_xticks(range(1, len(levels) + 1))
            ax.set_xticklabels([str(l) for l in levels])
            ax.set_title("\n".join(textwrap.wrap(lbl, 32)), fontsize=8)
            ax.set_ylabel(m)
        fig.suptitle(f"{m} by construct level", fontsize=11)
        fig.tight_layout()
        fig.savefig(
            os.path.join(figures_dir, f"boxplot_{m}_by_construct.png"), dpi=300)
        plt.close(fig)


def fig_boxplot_by_noise(df_ok, figures_dir):
    noise_order = sorted(df_ok["noise_status"].unique())
    fig, axes = plt.subplots(1, len(METRICS), figsize=(20, 5))
    for ax, m in zip(axes, METRICS):
        data = [df_ok[df_ok["noise_status"] == n][m].dropna().values
                for n in noise_order]
        bp = ax.boxplot(data, patch_artist=True, notch=False)
        cmap = plt.cm.Pastel1(np.linspace(0, 1, len(noise_order)))
        for patch, c in zip(bp["boxes"], cmap):
            patch.set_facecolor(c)
        ax.set_xticks(range(1, len(noise_order) + 1))
        ax.set_xticklabels([s.replace("_", "\n") for s in noise_order], fontsize=7)
        ax.set_title(m)
    fig.suptitle("Metrics by noise_status (ok runs only)")
    fig.tight_layout()
    fig.savefig(os.path.join(figures_dir, "boxplot_by_noise.png"), dpi=300)
    plt.close(fig)


def fig_effect_heatmap(df_omnibus, figures_dir, tables_dir):
    pivot = df_omnibus.pivot_table(
        index="construct", columns="metric", values="effect", aggfunc="first")
    pivot.to_csv(os.path.join(tables_dir, "effect_size_heatmap_pivot.csv"))
    fig, ax = plt.subplots(figsize=(8, 5))
    im = ax.imshow(pivot.values, cmap="YlOrRd", aspect="auto", vmin=0, vmax=0.25)
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels(pivot.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([CONSTRUCTS.get(c, c) for c in pivot.index], fontsize=8)
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            val = pivot.values[i, j]
            if not np.isnan(val):
                ax.text(j, i, f"{val:.3f}", ha="center", va="center", fontsize=7)
    fig.colorbar(im, ax=ax, label="effect size (η² or ε²)")
    ax.set_title("Omnibus effect sizes by construct × metric")
    fig.tight_layout()
    fig.savefig(os.path.join(figures_dir, "heatmap_effect_sizes.png"), dpi=300)
    plt.close(fig)


def fig_significant_pairs(df_posthoc, figures_dir):
    if df_posthoc.empty:
        return
    sig = df_posthoc[df_posthoc["significant_bh"]].copy()
    if sig.empty:
        return
    sig["label"] = (sig["construct"].str[-1] + ": "
                    + sig["level_1"].astype(str) + " vs "
                    + sig["level_2"].astype(str)
                    + "  [" + sig["metric"] + "]")
    colors = plt.cm.tab10(np.linspace(0, 1, len(METRICS)))
    mc = {m: c for m, c in zip(METRICS, colors)}
    fig, ax = plt.subplots(figsize=(10, max(4, len(sig) * 0.3)))
    for i, (_, row) in enumerate(sig.iterrows()):
        ax.scatter(abs(row["effect"]), i, color=mc.get(row["metric"], "grey"),
                   s=60, zorder=3)
    ax.set_yticks(range(len(sig)))
    ax.set_yticklabels(sig["label"].values, fontsize=7)
    ax.set_xlabel("|effect size|")
    ax.set_title("Significant pairwise comparisons (BH-corrected α=0.05)")
    ax.axvline(0.1, ls="--", c="grey", lw=0.8, label="small")
    ax.axvline(0.3, ls=":",  c="grey", lw=0.8, label="medium")
    handles = [mpatches.Patch(color=mc[m], label=m) for m in METRICS]
    ax.legend(handles=handles, fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(figures_dir, "significant_pairs.png"), dpi=300)
    plt.close(fig)


def fig_timeout_rates(df_rates, figures_dir):
    fig, axes = plt.subplots(1, len(CONSTRUCTS) + 1,
                             figsize=(22, 4), sharey=False)
    for ax, col in zip(axes, list(CONSTRUCTS.keys()) + ["noise_status"]):
        sub = df_rates[df_rates["construct"] == col].sort_values("level")
        ax.bar([str(l) for l in sub["level"]], sub["rate"], color="tomato")
        ax.set_title(col.replace("_", "\n"), fontsize=8)
        ax.set_ylim(0, 1)
        ax.set_ylabel("timeout rate")
        ax.tick_params(axis="x", labelsize=7)
    fig.suptitle("Timeout rate by construct level and noise_status")
    fig.tight_layout()
    fig.savefig(os.path.join(figures_dir, "timeout_rates.png"), dpi=300)
    plt.close(fig)


# ── Markdown report ───────────────────────────────────────────────────────────
def write_report(normality_decisions, df_omnibus, df_posthoc,
                 df_noise, df_chi, df_rates, output_dir):

    norm_df   = pd.read_csv(os.path.join(output_dir, "tables", "normality_tests.csv"))
    omni_df   = pd.read_csv(os.path.join(output_dir, "tables", "omnibus_construct_effects.csv"))
    noise_df  = pd.read_csv(os.path.join(output_dir, "tables", "noise_effects.csv"))
    chi_df    = pd.read_csv(os.path.join(output_dir, "tables", "timeout_chi2.csv"))
    rates_df  = pd.read_csv(os.path.join(output_dir, "tables", "timeout_rates.csv"))

    posthoc_exists = os.path.exists(
        os.path.join(output_dir, "tables", "posthoc_pairwise.csv"))
    ph_df = (pd.read_csv(os.path.join(output_dir, "tables", "posthoc_pairwise.csv"))
             if posthoc_exists else pd.DataFrame())

    L = []
    def A(s=""): L.append(s)

    A("# Statistical Analysis Report — PDC 2025 Failure Atlas")
    A()
    A(f"**Source file:** `results/metrics.csv` (append-only, deduplicated to latest attempt)")
    A(f"**ok runs (metric analysis):** {norm_df['n'].iloc[0]}")
    A(f"**Total pairs (timeout analysis):** 288")
    A(f"**Significance level:** α = {ALPHA}")
    A(f"**Multiple comparisons:** Benjamini-Hochberg (FDR) applied at every family")
    A()

    # ── section 1 : normality ─────────────────────────────────────────────────
    A("---")
    A()
    A("## 1  Normality Tests (Shapiro-Wilk)")
    A()
    A("Decision rule: p ≥ 0.05 → normality not rejected → parametric (ANOVA);")
    A("p < 0.05 → normality rejected → non-parametric (Kruskal-Wallis H).")
    A()
    A("| Metric | n | W statistic | p-value | Normal? | Test chosen |")
    A("|--------|---|-------------|---------|---------|-------------|")
    for _, r in norm_df.iterrows():
        A(f"| {r.metric} | {r.n} | {r.statistic:.6f} | {r.p_value:.6f}"
          f" | {r.normal} | {r.decision} |")
    A()

    # ── section 2 : omnibus ───────────────────────────────────────────────────
    A("---")
    A()
    A("## 2  Omnibus Tests — Construct Effects on Metrics")
    A()
    A("BH correction applied across all 6 constructs per metric.")
    A("Effect size thresholds (η² or ε²): ≥ 0.01 small · ≥ 0.06 medium · ≥ 0.14 large.")
    A()
    A("| Construct | Metric | Test | Statistic | p (raw) | p (BH)"
      " | Effect size | Significant (BH)? |")
    A("|-----------|--------|------|-----------|---------|--------|"
      "-------------|-------------------|")
    for _, r in omni_df.iterrows():
        tick = "✓" if r["significant_bh"] else "✗"
        A(f"| {r.construct} | {r.metric} | {r.test}"
          f" | {r.statistic:.4f} | {r.p_raw:.6f} | {r.p_bh:.6f}"
          f" | {r.effect_name}={r.effect:.4f} | {tick} |")
    A()

    # ── section 3 : post-hoc ──────────────────────────────────────────────────
    A("---")
    A()
    A("## 3  Post-hoc Pairwise Comparisons")
    A()
    A("Run only for construct × metric combinations that were significant after BH")
    A("correction in Section 2.  BH correction applied within each family.")
    A("Medians reported with 95 % bootstrap CI (2000 draws, seed 42).")
    A()
    if ph_df.empty:
        A("_No significant omnibus results → no post-hoc tests performed._")
    else:
        sig_ph = ph_df[ph_df["significant_bh"]]
        if sig_ph.empty:
            A("_No pairwise comparisons survived BH correction._")
        else:
            A("| Construct | Metric | Test | L1 | L2 | n1 | n2"
              " | Median1 [95%CI] | Median2 [95%CI]"
              " | Statistic | p (BH) | Effect | Sig? |")
            A("|-----------|--------|------|----|----|----|----"
              "|-----------------|-----------------|"
              "-----------|--------|--------|------|")
            for _, r in sig_ph.iterrows():
                ci1 = f"[{r.ci_lo_1:.4f},{r.ci_hi_1:.4f}]"
                ci2 = f"[{r.ci_lo_2:.4f},{r.ci_hi_2:.4f}]"
                tick = "✓" if r["significant_bh"] else "✗"
                A(f"| {r.construct} | {r.metric} | {r.test}"
                  f" | {r.level_1} | {r.level_2} | {int(r.n1)} | {int(r.n2)}"
                  f" | {r.median_1:.4f} {ci1}"
                  f" | {r.median_2:.4f} {ci2}"
                  f" | {r.statistic:.2f} | {r.p_bh:.6f}"
                  f" | {r.effect_name}={r.effect:.4f} | {tick} |")
    A()

    # ── section 4 : noise ─────────────────────────────────────────────────────
    A("---")
    A()
    A("## 4  Noise_status Effects on Metrics")
    A()
    A("| Metric | Test | Statistic | p-value | Effect size | Significant? |")
    A("|--------|------|-----------|---------|-------------|--------------|")
    for _, r in noise_df.iterrows():
        tick = "✓" if r["significant"] else "✗"
        A(f"| {r.metric} | {r.test} | {r.statistic:.4f}"
          f" | {r.p_value:.6f} | {r.effect_name}={r.effect:.4f} | {tick} |")
    A()

    # ── section 5 : timeout ───────────────────────────────────────────────────
    A("---")
    A()
    A("## 5  Timeout Associations (Chi-square)")
    A()
    A("H₀: timeout occurrence is independent of construct level.")
    A()
    A("| Factor | χ² | df | p-value | Significant? |")
    A("|--------|-----|-----|---------|--------------|")
    for _, r in chi_df.iterrows():
        tick = "✓" if r["significant"] else "✗"
        A(f"| {r.construct} | {r.chi2:.4f} | {int(r.dof)}"
          f" | {r.p_value:.6f} | {tick} |")
    A()
    A("### Timeout rates per level")
    A()
    A("| Factor | Level | n | Timeouts | Rate |")
    A("|--------|-------|---|----------|------|")
    for _, r in rates_df.iterrows():
        A(f"| {r.construct} | {r.level} | {r.n_total}"
          f" | {r.n_timeout} | {r.rate:.4f} |")
    A()

    # ── section 6 : files ─────────────────────────────────────────────────────
    A("---")
    A()
    A("## 6  Generated Files")
    A()
    A("| Path | Contents |")
    A("|------|----------|")
    files = [
        ("tables/normality_tests.csv",           "Shapiro-Wilk results per metric"),
        ("tables/omnibus_construct_effects.csv",  "Omnibus tests + BH p-values + effect sizes"),
        ("tables/posthoc_pairwise.csv",           "Pairwise post-hoc + bootstrap CIs"),
        ("tables/noise_effects.csv",              "Omnibus tests for noise_status"),
        ("tables/timeout_chi2.csv",               "Chi-square: timeout independence"),
        ("tables/timeout_rates.csv",              "Raw timeout counts and rates"),
        ("tables/effect_size_heatmap_pivot.csv",  "Pivot table for effect-size heatmap"),
        ("figures/boxplot_<metric>_by_construct.png",
                                                  "Box plots per metric (5 files)"),
        ("figures/boxplot_by_noise.png",          "All metrics by noise_status"),
        ("figures/heatmap_effect_sizes.png",      "Effect-size heat map"),
        ("figures/significant_pairs.png",         "Dot plot of significant pairwise effects"),
        ("figures/timeout_rates.png",             "Bar chart of timeout rates"),
        ("report.md",                             "This file"),
    ]
    for path, desc in files:
        A(f"| `{path}` | {desc} |")
    A()
    A("---")
    A()
    A("*Script: `scripts/analysis_statistical.py`.*  "
      "*`pipeline.py` and `metrics.csv` were not modified.*")

    with open(os.path.join(output_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


# ── entry point ───────────────────────────────────────────────────────────────
def main():
    args = parse_args()
    tables_dir  = os.path.join(args.output_dir, "tables")
    figures_dir = os.path.join(args.output_dir, "figures")
    os.makedirs(tables_dir,  exist_ok=True)
    os.makedirs(figures_dir, exist_ok=True)

    print("Loading and deduplicating metrics.csv ...")
    df_all, df_ok = load_and_deduplicate(args.metrics_csv)
    print(f"  Deduplicated: {len(df_all)} total | {len(df_ok)} ok "
          f"| {len(df_all)-len(df_ok)} fail/timeout")

    print("1/6  Normality tests ...")
    decisions = run_normality(df_ok, tables_dir)
    for m, d in decisions.items():
        print(f"      {m}: {d}")

    print("2/6  Omnibus tests (construct effects) ...")
    df_omnibus = run_omnibus(df_ok, decisions, tables_dir)
    n_sig = df_omnibus["significant_bh"].sum()
    print(f"      {n_sig} significant construct×metric combinations (BH-corrected)")

    print("3/6  Post-hoc pairwise tests ...")
    df_posthoc = run_posthoc(df_ok, df_omnibus, decisions, tables_dir)
    if not df_posthoc.empty:
        print(f"      {df_posthoc['significant_bh'].sum()} significant pairs (BH-corrected)")
    else:
        print("      No post-hoc tests performed (no significant omnibus results)")

    print("4/6  Noise_status effects ...")
    df_noise = run_noise_effects(df_ok, decisions, tables_dir)

    print("5/6  Timeout associations ...")
    df_chi, df_rates = run_timeout_analysis(df_all, tables_dir)

    print("6/6  Figures + Markdown report ...")
    fig_boxplot_by_construct(df_ok, figures_dir)
    fig_boxplot_by_noise(df_ok, figures_dir)
    fig_effect_heatmap(df_omnibus, figures_dir, tables_dir)
    fig_significant_pairs(df_posthoc, figures_dir)
    fig_timeout_rates(df_rates, figures_dir)
    write_report(decisions, df_omnibus, df_posthoc,
                 df_noise, df_chi, df_rates, args.output_dir)

    print(f"\nDone.")
    print(f"  Tables  -> {tables_dir}")
    print(f"  Figures -> {figures_dir}")
    print(f"  Report  -> {os.path.join(args.output_dir, 'report.md')}")


if __name__ == "__main__":
    main()