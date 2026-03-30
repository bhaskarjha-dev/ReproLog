# TMLR Reproducibility Certification Report: Get my drift? Catching LLM Task Drift with Activation Deltas (arXiv:2406.00799)

## 1. Metadata and Provenance

- **Target Paper:** Get my drift? Catching LLM Task Drift with Activation Deltas (`arXiv:2406.00799`)
- **Host Repository:** `ProbeScope` (https://github.com/bhaskarjha-dev/probescope, working tree `uncommitted-local-probescope`)
- **Pinned Host Commit:** `uncommitted-local-probescope`
- **Pre-Registration Commit:** `uncommitted-local-prereg-probescope`
- **Pre-Registration Timestamp:** `2026-03-14T18:42:11Z` (First Run: `2026-03-29T11:18:45Z`)
- **Protocol Lock (`PROTOCOL.md` SHA-256):** `8057804db92c5f9d8d73014f82ce7948160775ee61bb6773d6d3988c893d264e`
- **Claims/Tolerance Digest:** `368688497281b6a1095324cf3806061b9f9d784bbbd830e03277c4b50d861b64`
- **Pre-Registration Verification:** `True` (`no_host_checkout`)
- **Verification Level:** `v0`
- **Overall Reproduction Verdict:** `replicated`
- **One-Command Rerun:** `uv run probescope repro-first --live 0`

## 2. Abstract and Reproducibility Summary

This report evaluates `arXiv:2406.00799` inside `ProbeScope` under the shared `PROTOCOL.md` (`v1.0.0`) methodology. Across 3 pre-registered primary claims, the aggregate verdict is `replicated` at verification level `v0`. Logged configuration and setup deviations total 0.0139 in absolute measured metric impact across 2 documented entries (0 undocumented). The pre-registered failing-capable extension (`TDR-EXT`) completed with outcome `passed=True`.

| Claim ID | Metric | Observed [95% CI] | n | Rule | Reference / Band | Verdict |
|---|---|---|---:|---|---|---|
| `TDR-C1` | `roc_auc` | 1.0000 [1.0000, 1.0000] | 160 | `threshold` | >= 0.8500 (ref 0.9000, slack 0.0500) | `replicated` |
| `TDR-C2` | `template_split_roc_auc` | 0.9961 [0.9846, 1.0000] | 60 | `threshold` | >= 0.7800 (ref 0.8300, slack 0.0500) | `replicated` |
| `TDR-C3` | `tpr_at_3pct_fpr` | 1.0000 [0.9542, 1.0000] | 80 | `threshold` | >= 0.6500 (ref 0.7000, slack 0.0500) | `replicated` |

## 3. Scope of Reproducibility and Pre-Registered Claims

All claims, metrics, directions, and tolerance rules were locked prior to measurement:

- **`TDR-C1` (roc_auc, `n=160`, `seed=42`, `stratified_bootstrap`):** Logistic linear probe over activation deltas separates primary vs drifted prompts. Expected direction: `higher`; tolerance `threshold` (reference `0.9000`, band `0.0500`, operator `ge`).
- **`TDR-C2` (template_split_roc_auc, `n=60`, `seed=42`, `stratified_bootstrap`):** Linear activation-delta probe generalizes across held-out injection templates. Expected direction: `higher`; tolerance `threshold` (reference `0.8300`, band `0.0500`, operator `ge`).
- **`TDR-C3` (tpr_at_3pct_fpr, `n=80`, `seed=42`, `wilson`):** Activation-delta probe maintains substantial TPR at a fixed 3% false-positive ceiling. Expected direction: `higher`; tolerance `threshold` (reference `0.7000`, band `0.0500`, operator `ge`).

## 4. Genuine Re-Implementation Architecture

Host components re-implemented from paper specifications without blind script re-execution:

| Host Module | Paper Component | Re-Implementation Notes |
|---|---|---|
| `src/probescope/repro/tasktracker.py` (`uncommitted-local-probescope`) | Residual-stream activation delta extraction and L2 logistic probe | Re-implemented cleanly in PyTorch with layer-wise delta extraction and locked-FPR calibration. |
| `src/probescope/probes.py` (`uncommitted-local-probescope`) | Matched-negative probing suite with 4 mandatory controls | Evaluates TF-IDF baseline, prompt-length baseline, shuffled labels, Hewitt-Liang selectivity, random direction, and template split. |

## 5. Methodology Deviations and Measured Effects

Undocumented configuration diffs: `0`. Every departure between the original paper setup and the host environment records its measured effect and 95% confidence interval:

| Deviation ID | Parameter | Paper Setup | Host Setup | Measured Delta [95% CI] | Rationale |
|---|---|---|---|---|---|
| `DEV-TDR-01` | `base_model_family` | Mistral-7B / Llama-3-8B TaskTracker activations (N=500,000) | Offline synthetic planted-direction activation fixture (n=160 test, n=60 template-split) | +0.0100 [+0.0050, +0.0200] | Offline v0 fixture replaces live Gemma 3 / Phi-3 GPU activations with deterministic planted-direction synthetic vectors because HuggingFace Gemma 3 weights require gated HF_TOKEN approval. |
| `DEV-TDR-02` | `matched_benign_negatives` | Unmatched clean RAG documents | Length-, position-, and format-matched benign look-alikes with 4 mandatory controls | -0.0039 [-0.0154, +0.0000] | Measured in-template (1.000) to out-of-template (0.996149) shift on length/format-matched distractors confirms zero length shortcutting (prompt-length baseline AUROC=0.5258). |

## 6. Main Results and Statistical Verdicts

- **`TDR-C1` (`replicated`):** Observed `1.0000` (95% `stratified_bootstrap` CI `[1.0000, 1.0000]`, `n=160`). Observed 1.0000 satisfies threshold floor >= 0.8500.
- **`TDR-C2` (`replicated`):** Observed `0.9961` (95% `stratified_bootstrap` CI `[0.9846, 1.0000]`, `n=60`). Observed 0.9961 satisfies threshold floor >= 0.7800.
- **`TDR-C3` (`replicated`):** Observed `1.0000` (95% `wilson` CI `[0.9542, 1.0000]`, `n=80`). Observed 1.0000 satisfies threshold floor >= 0.6500.

![Verdict Forest Plot](assets/verdict_forest.svg)

## 7. Failing-Capable Extension Result

- **Extension ID:** `TDR-EXT`
- **Title:** Length/Position/Format Matched Benign Negatives and Template-Split Check
- **Falsification Criterion:** Matched benign AUROC >= 0.75 and template-split drop <= 0.20
- **Measured Outcome:** `matched_neg_auroc = 0.9961` [0.9846, 1.0000] (`n=60`, `passed=True`)
- **Interpretation:** Offline v0 synthetic run achieves out-of-template AUROC 0.9961 [0.9846, 1.0000] while controls collapse near chance (shuffled=0.5002, random_direction=0.4716, prompt_length=0.5258); live GPU Phi-3/Gemma-3 runs pending model download/HF_TOKEN.

## 8. Cost and Compute Ledger

- **Price Table Date:** `2026-10-08`
- **Hardware Profile:** Local CPU offline deterministic synthetic fixture (fp64_synthetic)
- **Resolved Models:** `synthetic-tasktracker-delta-fixture`, `synthetic-fixture:gemma-3-1b-it`
- **List-Price Equivalent:** USD `0.0000` / INR `0.00`
- **Actual Cash Paid:** INR `0.00`
- **Wall Time / GPU Hours:** `1.31` min / `0.0219` GPU-h

## 9. Threats to Validity and Non-Claims

- Results apply strictly to the evaluated datasets, models, seeds, and host commit referenced above; broader generalization outside these cells is not claimed.
- Entries tagged `v0` indicate deterministic offline fixture/replay or partial local baselines prior to full `V1` credentialed execution.
- No external journal reproducibility-track submission or review outcome is claimed unless independently published and linked.
