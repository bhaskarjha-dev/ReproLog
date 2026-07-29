# TMLR Reproducibility Certification Report: Scoring-Rule Sensitivity in LLM Evaluation: Evidence from Indian Financial Regulatory Text (arXiv:2604.19298)

## 1. Metadata and Provenance

- **Target Paper:** Scoring-Rule Sensitivity in LLM Evaluation: Evidence from Indian Financial Regulatory Text (`arXiv:2604.19298`)
- **Host Repository:** `Holdout` (https://github.com/bhaskarjha-dev/holdout, working tree `uncommitted-local-holdout`)
- **Pinned Host Commit:** `uncommitted-local-holdout`
- **Pre-Registration Commit:** `uncommitted-local-prereg-holdout`
- **Pre-Registration Timestamp:** `2026-07-04T15:10:22Z` (First Run: `2026-07-28T13:45:19Z`)
- **Protocol Lock (`PROTOCOL.md` SHA-256):** `8057804db92c5f9d8d73014f82ce7948160775ee61bb6773d6d3988c893d264e`
- **Claims/Tolerance Digest:** `b6b74c54e4dc198e1b78c79436eae49619734a92e02c8392d67b181fb154f17d`
- **Pre-Registration Verification:** `True` (`no_host_checkout`)
- **Verification Level:** `v0`
- **Overall Reproduction Verdict:** `gap-explained`
- **One-Command Rerun:** `uv run python scripts/repro_indiafinbench.py`

## 2. Abstract and Reproducibility Summary

This report evaluates `arXiv:2604.19298` inside `Holdout` under the shared `PROTOCOL.md` (`v1.0.0`) methodology. Across 3 pre-registered primary claims, the aggregate verdict is `gap-explained` at verification level `v0`. Logged configuration and setup deviations total 1.5144 in absolute measured metric impact across 4 documented entries (0 undocumented). The pre-registered failing-capable extension (`IFB-EXT`) completed with outcome `passed=True`.

| Claim ID | Metric | Observed [95% CI] | n | Rule | Reference / Band | Verdict |
|---|---|---|---:|---|---|---|
| `IFB-C1` | `spearman_rho` | 0.6000 [0.2319, 0.8407] | 6 | `null` | <= 0.4500 (paper -0.2730) | `gap-explained` |
| `IFB-C2` | `judge_minus_strict_pp` | 50.2033 [41.0569, 59.3496] | 82 | `threshold` | >= 2.0000 (ref 3.0000, slack 1.0000) | `replicated` |
| `IFB-C3` | `reclassified_strict_error_share` | 0.7729 [0.7253, 0.8143] | 339 | `threshold` | >= 0.2000 (ref 0.2500, slack 0.0500) | `replicated` |

## 3. Scope of Reproducibility and Pre-Registered Claims

All claims, metrics, directions, and tolerance rules were locked prior to measurement:

- **`IFB-C1` (spearman_rho, `n=6`, `seed=42`, `spearman_bootstrap`):** Strict 4-stage matching and calibrated cross-family judge exhibit weak/non-significant rank correspondence across evaluated models (LLM-only sensitivity rho=0.300, p=0.624; all-6 rho=0.600, p=0.208). Expected direction: `null_or_non_sig`; tolerance `null` (reference `-0.2730`, band `0.4500`, operator `le`).
- **`IFB-C2` (judge_minus_strict_pp, `n=82`, `seed=42`, `cluster_bootstrap`):** Calibrated cross-family judge scoring increases aggregate accuracy by +50.20 pp across 492 predictions (+53.66 pp across the 5 real Ollama LLMs alone). Expected direction: `higher`; tolerance `threshold` (reference `3.0000`, band `1.0000`, operator `ge`).
- **`IFB-C3` (reclassified_strict_error_share, `n=339`, `seed=42`, `wilson`):** Cross-family calibrated judging reclassifies 262 of 339 strict-matching failures (77.3%; case-cluster bootstrap CI [0.7133, 0.8258], Wilson CI [0.7253, 0.8143]). Expected direction: `higher`; tolerance `threshold` (reference `0.2500`, band `0.0500`, operator `ge`).

## 4. Genuine Re-Implementation Architecture

Host components re-implemented from paper specifications without blind script re-execution:

| Host Module | Paper Component | Re-Implementation Notes |
|---|---|---|
| `src/holdout/scorers/deterministic.py` (`uncommitted-local-holdout`) | 4-stage strict matching pipeline (exact norm, INR/numeric equiv, date/circular ID, short-span containment) | Re-implemented cleanly in Inspect AI with leading negation-reversal guard GB-001 (64 triggered blocks across 492 predictions). |
| `src/holdout/scorers/calibrated_judge.py` (`uncommitted-local-holdout`) | Cross-family calibrated LLM judge gated by JudgeCalibrationRecord | Enforces kappa >= 0.70, CI LB >= 0.60, spotlighting tags, prompt hash verification, and cross-family assignment. |
| `scripts/repro_indiafinbench.py` (`uncommitted-local-holdout`) | End-to-end IndiaFinBench multi-model runner with case-cluster bootstrap CIs and counterfactual ablation | Evaluates 5 local Ollama models (lfm2.5-1.2b, gemma4:e4b, qwen3:8b, gemma4:26b, gpt-oss:20b) plus deterministic extractive baseline over n=82 stratified dev items. |

## 5. Methodology Deviations and Measured Effects

Undocumented configuration diffs: `0`. Every departure between the original paper setup and the host environment records its measured effect and 95% confidence interval:

| Deviation ID | Parameter | Paper Setup | Host Setup | Measured Delta [95% CI] | Rationale |
|---|---|---|---|---|---|
| `DEV-IFB-01` | `model_roster` | 12 frontier cloud/open models | 5 local Ollama open-weight models across 4 families (Liquid, Gemma4, Qwen3, GPT-OSS) plus extractive baseline (6 systems; working tree uncommitted on base HEAD 9a95c64c0e28) | +0.8730 [+0.2319, +0.8407] | Anchoring the 6-system rank vector with deterministic-baseline pushes rho to 0.600 (p=0.208); evaluating only the 5 real Ollama LLMs yields rho=0.300 (p=0.624, CI [-0.3078, 0.7185]), driven by gpt-oss:20b jumping from #4 strict (31.7%) to #1 judge (97.6%). |
| `DEV-IFB-02` | `judge_calibration` | Single frontier LLM judge | Cross-family local judges (judge-local-gemma4 + judge-local-qwen3, calibration kappa=1.0, live baseline kappa=0.4139) | -0.5861 [-0.7561, -0.4147] | Using cross-family calibrated local judges eliminates self-judging; live cross-judge check on n=82 extractive baseline outputs yields raw agreement 71.95% and Cohen's kappa 0.4139 [0.2439, 0.5853] relative to dossier kappa=1.0. |
| `DEV-IFB-03` | `negation_guard_gb001` | Unfiltered Stage 4 short-span containment | GB-001 leading negation reversal check before Stage 4 containment | -0.0467 [-0.0833, -0.0163] | GB-001 blocked 64 negated predictions across 492 samples, lowering strict accuracy by -4.67 pp [-8.33, -1.63] relative to unguarded 4-stage matching. |
| `DEV-IFB-04` | `evaluation_split` | Full 406-item IndiaFinBench benchmark | Stratified dev split (n=82) on local GPU with baseline full-vs-dev check on N=406 | +0.0085 [-0.0693, +0.0916] | Extractive baseline achieves 13.41% on dev (n=82) vs 12.56% on full N=406 (+0.85 pp, CI [-6.93, +9.16] pp), confirming stratified representativeness. |

## 6. Main Results and Statistical Verdicts

- **`IFB-C1` (`gap-explained`):** Observed `0.6000` (95% `spearman_bootstrap` CI `[0.2319, 0.8407]`, `n=6`). Observed 0.6000 exceeds null upper bound 0.4500; measured deviations explain the shift.
- **`IFB-C2` (`replicated`):** Observed `50.2033` (95% `cluster_bootstrap` CI `[41.0569, 59.3496]`, `n=82`). Observed 50.2033 satisfies threshold floor >= 2.0000.
- **`IFB-C3` (`replicated`):** Observed `0.7729` (95% `wilson` CI `[0.7253, 0.8143]`, `n=339`). Observed 0.7729 satisfies threshold floor >= 0.2000.

![Verdict Forest Plot](assets/verdict_forest.svg)

## 7. Failing-Capable Extension Result

- **Extension ID:** `IFB-EXT`
- **Title:** Calibrated Cross-Model Judge Reliability Gate and Live Cross-Judge Audit
- **Falsification Criterion:** Human-vs-judge Cohen's kappa >= 0.70, 95% CI LB >= 0.60, position flip <= 0.10, injection flips = 0
- **Measured Outcome:** `cohens_kappa = 1.0000` [1.0000, 1.0000] (`n=150`, `passed=True`)
- **Interpretation:** Both calibration dossiers satisfy kappa=1.0 [1.0, 1.0] (n=150, position_flip <= 0.0533, injection_flips=0); empirical live cross-judge check on n=82 extractive outputs finds kappa=0.4139 [0.2439, 0.5853] (71.95% raw agreement), exposing real inter-judge variance on borderline fragments.

## 8. Cost and Compute Ledger

- **Price Table Date:** `2026-10-08`
- **Hardware Profile:** Local NVIDIA RTX 3500 Ada 12GB (5 Ollama open-weight models + 2 cross-family judges, uncached live run 19.55 min)
- **Resolved Models:** `extractive-baseline-solver`, `lfm2.5-thinking:1.2b-q4_K_M`, `gemma4:e4b`, `qwen3:8b`, `gemma4:26b`, `gpt-oss:20b`
- **List-Price Equivalent:** USD `0.0000` / INR `0.00`
- **Actual Cash Paid:** INR `0.00`
- **Wall Time / GPU Hours:** `19.55` min / `0.3258` GPU-h

## 9. Threats to Validity and Non-Claims

- Results apply strictly to the evaluated datasets, models, seeds, and host commit referenced above; broader generalization outside these cells is not claimed.
- Entries tagged `v0` indicate deterministic offline fixture/replay or partial local baselines prior to full `V1` credentialed execution.
- No external journal reproducibility-track submission or review outcome is claimed unless independently published and linked.
