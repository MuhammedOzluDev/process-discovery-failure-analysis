# Characterizing Construct-Specific Failure Modes of the Standard Inductive Miner

**A Self-Replay Statistical Analysis of the PDC 2025 Benchmark**

## Overview

This repository contains the experimental pipeline and statistical analysis code for a study investigating construct-specific performance differences and evaluation timeouts of the standard Inductive Miner on the Process Discovery Contest (PDC) 2025 benchmark.

The study examines how six process constructs and three noise conditions are associated with five evaluation metrics:

- Fitness
- Precision
- Generalization
- Simplicity
- Derived F1 score

The evaluation uses a self-replay protocol: each discovered model is evaluated against the same training log from which it was discovered. The derived F1 score is the harmonic mean of fitness and precision.

**Important:** The metrics reported in this study are not the PDC's official classification-based F-score. The pipeline does not implement the official test/base-log classification protocol.

## Experimental Design

The experiment covers:

- **96** distinct process-model configurations.
- **6** process constructs:
  - A: Long-term dependencies
  - B: Loop complexity
  - C: OR constructs
  - D: Routing via invisible transitions
  - E: Optional tasks
  - F: Duplicate activity labels
- **3** noise-condition labels:
  - Clean (`00`)
  - Noisy (`10`)
  - Noisy-preclassified (`11`)
- **288** deduplicated configuration-log evaluations.

The standard Inductive Miner was executed using its default parameterization through PM4Py.

### Final Evaluation Results

| Outcome | Count |
|---|---:|
| Total evaluations | 288 |
| Successful evaluations | 237 |
| Timeouts | 51 |
| Timeout rate | 17.7% |

All 51 unsuccessful evaluations were recorded as timeouts under a fixed 60-second per-log wall-clock limit.

The noisy and noisy-preclassified logs contain identical event sequences for this experiment. Since the standard Inductive Miner does not use the `pdc:isPos` trace labels, these two conditions produced identical evaluation results.

## Main Findings

The main findings reported in the study include:

- The loop construct produced the largest observed effects on precision, simplicity and F1.
- The observed loop effect was driven by the presence versus absence of a loop, rather than by the distinction between simple and complex loops.
- Long-term dependencies and OR constructs were also associated with differences in multiple quality metrics.
- Duplicate activity labels showed smaller and less robust effects.
- Generalization and simplicity were significantly associated with noise condition in the primary omnibus analyses.
- Of the 51 timeouts, 47 occurred during footprint-based fitness computation.
- Timeout patterns varied across loop levels and noise conditions.

The repository's analysis scripts implement the statistical procedures and robustness analyses described in the accompanying study.

## Repository Structure

```text
PDC2025/
├── config.py
├── pipeline.py
├── build_manifest.py
├── src/
│   ├── discover.py
│   ├── evaluate.py
│   └── metrics.py
├── scripts/
│   ├── analysis_statistical.py
│   ├── extra_analysis.py
│   ├── analysis_failure_Atlas.py
│   ├── check_noise_direction.py
│   └── check_noise_identity.py
├── results/
│   ├── analysis/
│   │   ├── statistical/
│   │   └── failure_atlas/
│   ├── experiment_info.json
│   ├── metrics.csv
│   └── runtime.csv
├── requirements.txt
└── README.md
```

Generated Petri nets, raw event logs, temporary files, and execution logs are not included in the repository.

## Requirements

- Python 3.12
- PM4Py 2.7.23.3
- Python packages listed in `requirements.txt`

## Installation

Clone the repository:

```bash
git clone https://github.com/MuhammedOzluDev/process-discovery-failure-analysis.git
cd process-discovery-failure-analysis
```

Create and activate a virtual environment.

**Windows PowerShell:**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Dataset Preparation

The experiment uses the PDC 2025 training logs.

The raw event logs are not included in this repository. Obtain the dataset from its original source:

Verbeek, E. (2025). *Process Discovery Contest 2025* (Version 1). 4TU.ResearchData.

Place the required training logs and manifest files in the directory structure expected by `config.py`.

```text
data/
├── Training_Logs/
├── Models/
├── Ground_Truth_Logs/
├── dataset_manifest.csv
└── model_manifest.csv
```

The pipeline uses the training logs and dataset manifest. Ground-truth models and paired test/base logs are not used in the reported self-replay evaluation.

## Running the Pipeline

Run a small diagnostic execution:

```bash
python pipeline.py --debug
```

Run the full discovery and evaluation pipeline:

```bash
python pipeline.py
```

The pipeline uses a fixed 60-second timeout for each algorithm-log evaluation. Results are appended to the output files, and previously successful evaluations are skipped when resuming a run.

**Note:** Re-running the pipeline may append additional attempts for evaluations that previously failed. The reported 288 evaluations refer to the deterministically deduplicated final dataset used in the paper, not necessarily the total number of rows in the raw append-only output.

## Statistical Analysis

The analysis scripts reproduce the statistical evaluation and robustness checks described in the study.

Main statistical analysis:

```bash
python scripts/analysis_statistical.py
```

Additional analysis:

```bash
python scripts/extra_analysis.py
```

Failure-atlas analysis:

```bash
python scripts/analysis_failure_Atlas.py
```

Noise-condition checks:

```bash
python scripts/check_noise_direction.py
python scripts/check_noise_identity.py
```

The statistical analysis includes:

- Shapiro-Wilk normality tests
- Kruskal-Wallis omnibus tests
- Mann-Whitney U post-hoc comparisons
- Benjamini-Hochberg false discovery rate correction
- Effect-size estimation
- Bootstrap confidence intervals
- Timeout association analysis
- Configuration-level and timeout-sensitivity robustness analyses

## Reproducibility

The main experimental parameters are centrally defined in `config.py`.

| Parameter | Value |
|---|---|
| Discovery algorithm | Standard Inductive Miner |
| PM4Py version | 2.7.23.3 |
| Metric mode | Fast (footprint-based fitness and precision) |
| Per-log timeout | 60 seconds |
| Random seed | 42 |
| Active algorithms | Inductive Miner |

The random seed is reserved in the configuration; the discovery pipeline itself does not perform random sampling. Bootstrap procedures in the statistical analysis use a fixed seed of 42.

## Scope and Limitations

The study evaluates only the standard Inductive Miner with default parameters on the PDC 2025 training logs.

The reported metrics are self-replay measurements, not held-out test-set measurements or official PDC classification scores. The findings describe statistical associations and do not establish causal relationships.

The results should therefore be interpreted within the scope of the evaluated algorithm, benchmark, and evaluation protocol.

## Citation

If you use this repository or build upon the reported analysis, please cite the accompanying research paper:

**Özlü, M.** *Characterizing Construct-Specific Failure Modes of the Standard Inductive Miner: A Self-Replay Statistical Analysis of the PDC 2025 Benchmark.*

Publication details will be added when available.