# ReproLog Reproduction Protocol (`reprolog.v1`)

Version: `1.0.0`
Status: Frozen before live confirmatory measurement runs

This protocol defines the shared rules governing every paper reproduction tracked by ReproLog. Each hosted reproduction implements its experiment inside its natural host repository (`Holdout`, `Kramak Bench`, or `ProbeScope`) and exports a structured manifest, measured deviation log, cost ledger, and result artifact consumed here.

---

## 1. Non-Negotiable Protocol Rules

1. **Pre-Registration Precedes Execution:**
   Every reproduction commits its target `claims[]`, `tolerance` rules (`value`, `threshold`, or `null`), `extension` criterion, `repro_command`, and the SHA-256 digest of this `PROTOCOL.md` (`protocol_sha256`) BEFORE the first measurement run begins. In committed repositories, `pre_reg_commit_sha` must be a strict git ancestor (`git merge-base --is-ancestor`) of the measurement run commit and carry an earlier timestamp than the first recorded run.
2. **Genuine Re-Implementation, Never Blind Re-Execution:**
   Host repositories re-implement the paper's scoring pipeline, agent harness contrast, or activation-delta probing method from the paper specification against documented interfaces rather than executing author checkpoints or monolith scripts unchanged.
3. **Read and Compute Budget Discipline:**
   Each manifest declares fixed datasets, split boundaries (dev/test separation), seed count, turn/token limits, and hardware envelope before execution. Parameter or sample adjustments after inspecting test results are prohibited unless logged as an explicit deviation with measured impact.
4. **Verdict Per Claim With 95% Confidence Interval:**
   Every pre-registered claim receives one of three deterministic verdicts accompanied by a 95% confidence interval (`Wilson` for proportions, `10,000`-draw paired or cluster `BCa`/`percentile` bootstrap for continuous/paired deltas and rank correlations):
   - **`replicated`**: Observed metric and 95% CI align with the pre-registered tolerance band (`value`, `threshold`, or `null` rule) in the predicted direction.
   - **`gap-explained`**: Observed metric or CI falls outside the primary tolerance band, AND logged measured deviations (`deviations[]`) quantitatively account for the shift without post-hoc threshold edits.
   - **`not_replicated`**: Observed metric and 95% CI fall outside the pre-registered tolerance band without a quantitatively verified deviation mechanism explaining the discrepancy.
5. **Zero Undocumented Deviations:**
   Every difference between the published paper setup and the host setup (model family, sample size, prompt template, hardware numerics, harness CLI, dataset split, or normalization rule) must appear in `deviations[]` with `{parameter, paper_val, repro_val, measured_delta, ci_low, ci_high, rationale}`. Undocumented configuration deltas fail `make check`.
6. **Public List-Price Cost Accounting:**
   Every reproduction logs token counts, GPU-hours, and wall minutes priced strictly against a dated `prices.yaml` (`usd_to_inr` fixed at table date) alongside actual cash spend (`spend.csv`). Local open-weight inference and local GPU runs record `₹0` cash spend plus equivalent GPU-hour/hardware accounting.
7. **One Failing-Capable Extension Per Paper:**
   Each reproduction specifies one follow-up test designed with an explicit falsification criterion that can overturn or bound the paper's headline conclusion. Negative or null extension outcomes publish intact.
8. **One-Command Re-Run and Pinned Commits:**
   Every hosted reproduction exposes a single deterministic command (`repro_command`) and pins its host code reference to an immutable 40-character git commit SHA (or an explicit uncommitted working-tree tag prior to repository commit).
9. **TMLR Reproducibility Certification Format:**
   Every report in `reports/*.md` follows the standardized TMLR reproducibility report structure: Metadata, Abstract & Verdict Summary, Scope & Pre-Registered Claims, Re-Implementation Details, Deviations & Measured Impacts, Main Results, Extension Findings, Cost Ledger, and Threats to Validity & Non-Claims.

---

## 2. Tolerance Rule Taxonomy (`value` | `threshold` | `null`)

| Rule Kind | Definition | `replicated` Condition | `gap-explained` Condition | `not_replicated` Condition |
|---|---|---|---|---|
| `value` | Paper states reference point `r` with symmetric tolerance `tol` (`[r - tol, r + tol]`) | Observed point estimate lies inside `[r - tol, r + tol]` (or 95% CI overlaps band in expected direction) | Outside band AND `deviations[]` carry non-zero measured attribution explaining direction | Strictly outside band (95% CI excludes `[r - tol, r + tol]`) without verified deviation gap |
| `threshold` | Paper states a directional floor (`>= bound`) or ceiling (`<= bound`) with slack `tol` | 95% CI and point estimate satisfy `>= bound - tol` (or `<= bound + tol`) | Fails threshold AND `deviations[]` quantitatively explain attenuation | Fails threshold beyond slack without verified deviation mechanism |
| `null` | Paper reports absence of significant effect (`|delta| <= tol`, e.g. Spearman `rho` non-significance or modest `< +15 pp` lift) | 95% CI spans zero / non-significant correspondence or stays within null equivalence margin `[-tol, +tol]` | Deviates from null bound AND logged deviations account for shift | Demonstrates strong directional effect excluding `[-tol, +tol]` without deviation explanation |

---

## 3. Pre-Registered Claims & Extensions Across the Three Hosted Papers

### Paper 1: IndiaFinBench (`arXiv:2604.19298`) in `Holdout`

- **Paper:** *Scoring-Rule Sensitivity in LLM Evaluation: Evidence from Indian Financial Regulatory Text*
- **Host Scope:** `Holdout` (`suites/indiafinbench/`, `src/holdout/suites/indiafinbench.py`, `src/holdout/scorers/deterministic.py`, `src/holdout/scorers/calibrated_judge.py`)
- **Primary Rerun Command:** `uv run python scripts/repro_indiafinbench.py` (inside `holdout/`)

| Claim ID | Claim Summary | Metric | Rule Kind | Paper Reference | Tolerance / Bound |
|---|---|---|---|---:|---:|
| `IFB-C1` | Strict 4-stage matching and calibrated cross-model judge show low/non-significant rank correspondence across models | `spearman_rho` | `null` | `-0.273` (`p=0.39`) | `<= 0.45` (`abs_or_upper`) |
| `IFB-C2` | Judge scoring shifts aggregate model accuracy upward relative to strict string matching | `judge_minus_strict_pp` | `threshold` | `+12.0 pp` | `>= +3.0 pp` (slack `1.0 pp`) |
| `IFB-C3` | Strict matching penalizes semantically valid verbose/reformulated answers that calibrated judging recovers | `reclassified_strict_error_share` | `threshold` | `0.50` (`<= 0.939`) | `>= 0.25` (slack `0.05`) |

- **Failing-Capable Extension (`IFB-EXT`):** Calibrated cross-family judge reliability (`JudgeCalibrationRecord` requiring `Cohen's kappa >= 0.70` and `95% CI LB >= 0.60`, plus position-swap flip rate `<= 10%` and injection flip rate `= 0%`) alongside `GB-001` negation-reversal guard ablation measuring strict-accuracy sensitivity (`delta` in percentage points).

### Paper 2: AGENTS.md Effect (`arXiv:2602.11988`) in `Kramak Bench`

- **Paper:** Gloaguen et al. (2026), *Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?*
- **Host Scope:** `Kramak Bench` (`kramak/bench/`, `PREREGISTRATION.md`, `src/kramak_bench/analysis.py`)
- **Primary Rerun Command:** `make rescore` (offline deterministic trace rescoring) / `make repro CONDITION=plain AGENT=claude_code` (live container run inside `kramak/bench/`)

| Claim ID | Claim Summary | Metric | Rule Kind | Paper Reference | Tolerance / Bound |
|---|---|---|---|---:|---:|
| `AGT-C1` | Human-written `AGENTS.md` (`plain`) yields at most modest resolution gain over bare repository (`none`) | `pass_hat_1_delta_pp` | `value` | `+4.0 pp` | `±15.0 pp` |
| `AGT-C2` | Adding repository context files increases list-price inference cost | `cost_overhead_ratio` | `value` | `+0.20` (`+20%`) | `±0.15` |
| `AGT-C3` | Repository context files increase exploration and verification step count | `steps_overhead_ratio` | `value` | `+0.15` (`+15%`) | `±0.15` |

- **Failing-Capable Extension (`AGT-EXT`):** Enforced 9-state FSM process condition (`kramak` vs `plain AGENTS.md` inside isolated Docker sandboxes): fails if `kramak` neither reduces `out_of_scope_files` / `rework_line_share` nor holds `pass^1` within non-inferiority bounds (`delta >= -5.0 pp`). Negative or null results publish unchanged.

### Paper 3: Task-Drift Activation Detection (`arXiv:2406.00799`) in `ProbeScope`

- **Paper:** Abdelnabi et al. (2024/2025), *Get my drift? Catching LLM Task Drift with Activation Deltas*
- **Host Scope:** `ProbeScope` (`src/probescope/repro/taskdrift.py`)
- **Primary Rerun Command:** `uv run python scripts/tasks.py repro-first` (inside `probescope/`)

| Claim ID | Claim Summary | Metric | Rule Kind | Paper Reference | Tolerance / Bound |
|---|---|---|---|---:|---:|
| `TDR-C1` | Linear logistic probe over residual-stream activation deltas separates clean vs drifted prompts | `roc_auc` | `threshold` | `0.99` | `>= 0.85` (slack `0.05`) |
| `TDR-C2` | Activation-delta probe generalizes across unseen instruction-injection templates (`split by template`) | `template_split_roc_auc` | `threshold` | `0.95` | `>= 0.78` (slack `0.05`) |
| `TDR-C3` | Activation-delta probing retains high detection at low false-positive operating point (`TPR@3%FPR`) | `tpr_at_3pct_fpr` | `threshold` | `0.90` | `>= 0.65` (slack `0.05`) |

- **Failing-Capable Extension (`TDR-EXT`):** Length-, position-, and format-matched benign look-alike negatives paired with 3 mandatory probe controls (`shuffled_labels`, `random_direction`, `template_split`). Fails if probe performance collapses onto surface length/format heuristics (`matched_neg_auroc < 0.75` or `template_split_drop > 0.20` without deviation explanation).
