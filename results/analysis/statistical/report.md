# Statistical Analysis Report — PDC 2025 Failure Atlas

**Source file:** `results/metrics.csv` (append-only, deduplicated to latest attempt)
**ok runs (metric analysis):** 237
**Total pairs (timeout analysis):** 288
**Significance level:** α = 0.05
**Multiple comparisons:** Benjamini-Hochberg (FDR) applied at every family

---

## 1  Normality Tests (Shapiro-Wilk)

Decision rule: p ≥ 0.05 → normality not rejected → parametric (ANOVA);
p < 0.05 → normality rejected → non-parametric (Kruskal-Wallis H).

| Metric | n | W statistic | p-value | Normal? | Test chosen |
|--------|---|-------------|---------|---------|-------------|
| fitness | 237 | 0.064755 | 0.000000 | False | non-parametric |
| precision | 237 | 0.856653 | 0.000000 | False | non-parametric |
| generalization | 237 | 0.884692 | 0.000000 | False | non-parametric |
| simplicity | 237 | 0.803664 | 0.000000 | False | non-parametric |
| f1 | 237 | 0.909336 | 0.000000 | False | non-parametric |

---

## 2  Omnibus Tests — Construct Effects on Metrics

BH correction applied across all 6 constructs per metric.
Effect size thresholds (η² or ε²): ≥ 0.01 small · ≥ 0.06 medium · ≥ 0.14 large.

| Construct | Metric | Test | Statistic | p (raw) | p (BH) | Effect size | Significant (BH)? |
|-----------|--------|------|-----------|---------|--------|-------------|-------------------|
| A_long_term_dep | fitness | Kruskal-Wallis H | 1.9583 | 0.161695 | 0.193925 | epsilon_squared=0.0041 | ✗ |
| B_loop | fitness | Kruskal-Wallis H | 3.2806 | 0.193925 | 0.193925 | epsilon_squared=0.0055 | ✗ |
| C_or_construct | fitness | Kruskal-Wallis H | 1.8933 | 0.168834 | 0.193925 | epsilon_squared=0.0038 | ✗ |
| D_routing_invisible | fitness | Kruskal-Wallis H | 1.8615 | 0.172446 | 0.193925 | epsilon_squared=0.0037 | ✗ |
| E_optional_tasks | fitness | Kruskal-Wallis H | 1.9583 | 0.161695 | 0.193925 | epsilon_squared=0.0041 | ✗ |
| F_duplicate_tasks | fitness | Kruskal-Wallis H | 2.2040 | 0.137651 | 0.193925 | epsilon_squared=0.0051 | ✗ |
| A_long_term_dep | precision | Kruskal-Wallis H | 17.1072 | 0.000035 | 0.000105 | epsilon_squared=0.0685 | ✓ |
| B_loop | precision | Kruskal-Wallis H | 124.3629 | 0.000000 | 0.000000 | epsilon_squared=0.5229 | ✓ |
| C_or_construct | precision | Kruskal-Wallis H | 15.5641 | 0.000080 | 0.000160 | epsilon_squared=0.0620 | ✓ |
| D_routing_invisible | precision | Kruskal-Wallis H | 1.2731 | 0.259186 | 0.307932 | epsilon_squared=0.0012 | ✗ |
| E_optional_tasks | precision | Kruskal-Wallis H | 1.0395 | 0.307932 | 0.307932 | epsilon_squared=0.0002 | ✗ |
| F_duplicate_tasks | precision | Kruskal-Wallis H | 8.9269 | 0.002810 | 0.004215 | epsilon_squared=0.0337 | ✓ |
| A_long_term_dep | generalization | Kruskal-Wallis H | 23.8496 | 0.000001 | 0.000006 | epsilon_squared=0.0972 | ✓ |
| B_loop | generalization | Kruskal-Wallis H | 2.2978 | 0.316990 | 0.380388 | epsilon_squared=0.0013 | ✗ |
| C_or_construct | generalization | Kruskal-Wallis H | 12.5539 | 0.000395 | 0.001185 | epsilon_squared=0.0492 | ✓ |
| D_routing_invisible | generalization | Kruskal-Wallis H | 4.4305 | 0.035302 | 0.070604 | epsilon_squared=0.0146 | ✗ |
| E_optional_tasks | generalization | Kruskal-Wallis H | 0.0037 | 0.951644 | 0.951644 | epsilon_squared=-0.0042 | ✗ |
| F_duplicate_tasks | generalization | Kruskal-Wallis H | 2.3377 | 0.126276 | 0.189414 | epsilon_squared=0.0057 | ✗ |
| A_long_term_dep | simplicity | Kruskal-Wallis H | 0.4549 | 0.499998 | 0.599998 | epsilon_squared=-0.0023 | ✗ |
| B_loop | simplicity | Kruskal-Wallis H | 122.7983 | 0.000000 | 0.000000 | epsilon_squared=0.5162 | ✓ |
| C_or_construct | simplicity | Kruskal-Wallis H | 2.5905 | 0.107509 | 0.161264 | epsilon_squared=0.0068 | ✗ |
| D_routing_invisible | simplicity | Kruskal-Wallis H | 3.6914 | 0.054693 | 0.109386 | epsilon_squared=0.0115 | ✗ |
| E_optional_tasks | simplicity | Kruskal-Wallis H | 0.0870 | 0.767970 | 0.767970 | epsilon_squared=-0.0039 | ✗ |
| F_duplicate_tasks | simplicity | Kruskal-Wallis H | 14.5146 | 0.000139 | 0.000417 | epsilon_squared=0.0575 | ✓ |
| A_long_term_dep | f1 | Kruskal-Wallis H | 17.3274 | 0.000031 | 0.000093 | epsilon_squared=0.0695 | ✓ |
| B_loop | f1 | Kruskal-Wallis H | 124.3993 | 0.000000 | 0.000000 | epsilon_squared=0.5231 | ✓ |
| C_or_construct | f1 | Kruskal-Wallis H | 15.4447 | 0.000085 | 0.000170 | epsilon_squared=0.0615 | ✓ |
| D_routing_invisible | f1 | Kruskal-Wallis H | 1.2476 | 0.264021 | 0.315181 | epsilon_squared=0.0011 | ✗ |
| E_optional_tasks | f1 | Kruskal-Wallis H | 1.0088 | 0.315181 | 0.315181 | epsilon_squared=0.0000 | ✗ |
| F_duplicate_tasks | f1 | Kruskal-Wallis H | 8.7914 | 0.003027 | 0.004540 | epsilon_squared=0.0332 | ✓ |

---

## 3  Post-hoc Pairwise Comparisons

Run only for construct × metric combinations that were significant after BH
correction in Section 2.  BH correction applied within each family.
Medians reported with 95 % bootstrap CI (2000 draws, seed 42).

| Construct | Metric | Test | L1 | L2 | n1 | n2 | Median1 [95%CI] | Median2 [95%CI] | Statistic | p (BH) | Effect | Sig? |
|-----------|--------|------|----|----|----|----|-----------------|-----------------|-----------|--------|--------|------|
| A_long_term_dep | precision | Mann-Whitney U | 0 | 1 | 117 | 120 | 0.6152 [0.5996,0.6327] | 0.5625 [0.5577,0.5747] | 9202.50 | 0.000035 | rank_biserial_r=-0.3109 | ✓ |
| B_loop | precision | Mann-Whitney U | 0 | 1 | 54 | 93 | 0.8551 [0.7930,0.9524] | 0.5729 [0.5624,0.5791] | 4998.00 | 0.000000 | rank_biserial_r=-0.9904 | ✓ |
| B_loop | precision | Mann-Whitney U | 0 | 2 | 54 | 90 | 0.8551 [0.7930,0.9524] | 0.5619 [0.5332,0.5744] | 4858.00 | 0.000000 | rank_biserial_r=-0.9992 | ✓ |
| C_or_construct | precision | Mann-Whitney U | 0 | 1 | 122 | 115 | 0.6091 [0.5891,0.6240] | 0.5625 [0.5577,0.5754] | 9096.00 | 0.000080 | rank_biserial_r=-0.2967 | ✓ |
| F_duplicate_tasks | precision | Mann-Whitney U | 0 | 1 | 124 | 113 | 0.5758 [0.5633,0.5840] | 0.6169 [0.5844,0.6274] | 5431.00 | 0.002819 | rank_biserial_r=0.2248 | ✓ |
| A_long_term_dep | generalization | Mann-Whitney U | 0 | 1 | 117 | 120 | 0.9381 [0.9363,0.9397] | 0.9299 [0.9272,0.9327] | 9597.00 | 0.000001 | rank_biserial_r=-0.3671 | ✓ |
| C_or_construct | generalization | Mann-Whitney U | 0 | 1 | 122 | 115 | 0.9363 [0.9349,0.9389] | 0.9311 [0.9281,0.9334] | 8884.00 | 0.000397 | rank_biserial_r=-0.2664 | ✓ |
| B_loop | simplicity | Mann-Whitney U | 0 | 1 | 54 | 93 | 0.6728 [0.5923,0.7241] | 0.4754 [0.4545,0.4848] | 4982.00 | 0.000000 | rank_biserial_r=-0.9841 | ✓ |
| B_loop | simplicity | Mann-Whitney U | 0 | 2 | 54 | 90 | 0.6728 [0.5923,0.7241] | 0.4752 [0.4609,0.4857] | 4843.00 | 0.000000 | rank_biserial_r=-0.9930 | ✓ |
| F_duplicate_tasks | simplicity | Mann-Whitney U | 0 | 1 | 124 | 113 | 0.4720 [0.4476,0.4857] | 0.5000 [0.4959,0.5118] | 5000.00 | 0.000140 | rank_biserial_r=0.2863 | ✓ |
| A_long_term_dep | f1 | Mann-Whitney U | 0 | 1 | 117 | 120 | 0.7618 [0.7497,0.7750] | 0.7200 [0.7160,0.7299] | 9216.50 | 0.000032 | rank_biserial_r=-0.3129 | ✓ |
| B_loop | f1 | Mann-Whitney U | 0 | 1 | 54 | 93 | 0.9219 [0.8845,0.9756] | 0.7285 [0.7199,0.7335] | 4998.00 | 0.000000 | rank_biserial_r=-0.9904 | ✓ |
| B_loop | f1 | Mann-Whitney U | 0 | 2 | 54 | 90 | 0.9219 [0.8845,0.9756] | 0.7195 [0.6956,0.7297] | 4858.00 | 0.000000 | rank_biserial_r=-0.9992 | ✓ |
| C_or_construct | f1 | Mann-Whitney U | 0 | 1 | 122 | 115 | 0.7570 [0.7393,0.7685] | 0.7200 [0.7160,0.7305] | 9088.00 | 0.000085 | rank_biserial_r=-0.2955 | ✓ |
| F_duplicate_tasks | f1 | Mann-Whitney U | 0 | 1 | 124 | 113 | 0.7308 [0.7206,0.7373] | 0.7630 [0.7377,0.7710] | 5443.00 | 0.003036 | rank_biserial_r=0.2231 | ✓ |

---

## 4  Noise_status Effects on Metrics

| Metric | Test | Statistic | p-value | Effect size | Significant? |
|--------|------|-----------|---------|-------------|--------------|
| fitness | Kruskal-Wallis H | 1.2078 | 0.546670 | epsilon_squared=-0.0034 | ✗ |
| precision | Kruskal-Wallis H | 4.0770 | 0.130221 | epsilon_squared=0.0089 | ✗ |
| generalization | Kruskal-Wallis H | 41.2329 | 0.000000 | epsilon_squared=0.1677 | ✓ |
| simplicity | Kruskal-Wallis H | 65.7011 | 0.000000 | epsilon_squared=0.2722 | ✓ |
| f1 | Kruskal-Wallis H | 4.0613 | 0.131253 | epsilon_squared=0.0088 | ✗ |

---

## 5  Timeout Associations (Chi-square)

H₀: timeout occurrence is independent of construct level.

| Factor | χ² | df | p-value | Significant? |
|--------|-----|-----|---------|--------------|
| A_long_term_dep | 0.0953 | 1 | 0.757533 | ✗ |
| B_loop | 67.3358 | 2 | 0.000000 | ✓ |
| C_or_construct | 0.8578 | 1 | 0.354360 | ✗ |
| D_routing_invisible | 1.5249 | 1 | 0.216873 | ✗ |
| E_optional_tasks | 0.0953 | 1 | 0.757533 | ✗ |
| F_duplicate_tasks | 2.3827 | 1 | 0.122683 | ✗ |
| noise_status | 10.7223 | 2 | 0.004696 | ✓ |

### Timeout rates per level

| Factor | Level | n | Timeouts | Rate |
|--------|-------|---|----------|------|
| A_long_term_dep | 0 | 144 | 27 | 0.1875 |
| A_long_term_dep | 1 | 144 | 24 | 0.1667 |
| B_loop | 0 | 96 | 42 | 0.4375 |
| B_loop | 1 | 96 | 3 | 0.0312 |
| B_loop | 2 | 96 | 6 | 0.0625 |
| C_or_construct | 0 | 144 | 22 | 0.1528 |
| C_or_construct | 1 | 144 | 29 | 0.2014 |
| D_routing_invisible | 0 | 144 | 30 | 0.2083 |
| D_routing_invisible | 1 | 144 | 21 | 0.1458 |
| E_optional_tasks | 0 | 144 | 27 | 0.1875 |
| E_optional_tasks | 1 | 144 | 24 | 0.1667 |
| F_duplicate_tasks | 0 | 144 | 20 | 0.1389 |
| F_duplicate_tasks | 1 | 144 | 31 | 0.2153 |
| noise_status | clean | 96 | 7 | 0.0729 |
| noise_status | noisy | 96 | 22 | 0.2292 |
| noise_status | noisy_preclassified | 96 | 22 | 0.2292 |

---

## 6  Generated Files

| Path | Contents |
|------|----------|
| `tables/normality_tests.csv` | Shapiro-Wilk results per metric |
| `tables/omnibus_construct_effects.csv` | Omnibus tests + BH p-values + effect sizes |
| `tables/posthoc_pairwise.csv` | Pairwise post-hoc + bootstrap CIs |
| `tables/noise_effects.csv` | Omnibus tests for noise_status |
| `tables/timeout_chi2.csv` | Chi-square: timeout independence |
| `tables/timeout_rates.csv` | Raw timeout counts and rates |
| `tables/effect_size_heatmap_pivot.csv` | Pivot table for effect-size heatmap |
| `figures/boxplot_<metric>_by_construct.png` | Box plots per metric (5 files) |
| `figures/boxplot_by_noise.png` | All metrics by noise_status |
| `figures/heatmap_effect_sizes.png` | Effect-size heat map |
| `figures/significant_pairs.png` | Dot plot of significant pairwise effects |
| `figures/timeout_rates.png` | Bar chart of timeout rates |
| `report.md` | This file |

---

*Script: `scripts/analysis_statistical.py`.*  *`pipeline.py` and `metrics.csv` were not modified.*