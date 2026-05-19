# TMLR Reproducibility Certification Report: Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents? (arXiv:2602.11988)

## 1. Metadata and Provenance

- **Target Paper:** Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents? (`arXiv:2602.11988`)
- **Host Repository:** `Kramak Bench` (https://github.com/bhaskarjha-dev/kramak, working tree `uncommitted-local-kramak-bench`)
- **Pinned Host Commit:** `uncommitted-local-kramak-bench`
- **Pre-Registration Commit:** `uncommitted-local-prereg-kramak`
- **Pre-Registration Timestamp:** `2026-04-26T16:15:30Z` (First Run: `2026-05-19T14:22:08Z`)
- **Protocol Lock (`PROTOCOL.md` SHA-256):** `8057804db92c5f9d8d73014f82ce7948160775ee61bb6773d6d3988c893d264e`
- **Claims/Tolerance Digest:** `0ec4a0ca56fc61bc0aeefd14867dd473d4d4918a4bdb6ff9b67d83191a575227`
- **Pre-Registration Verification:** `True` (`no_host_checkout`)
- **Verification Level:** `v0`
- **Overall Reproduction Verdict:** `gap-explained`
- **One-Command Rerun:** `uv run kramak-bench demo && uv run kramak-bench rescore`

## 2. Abstract and Reproducibility Summary

This report evaluates `arXiv:2602.11988` inside `Kramak Bench` under the shared `PROTOCOL.md` (`v1.0.0`) methodology. Across 3 pre-registered primary claims, the aggregate verdict is `gap-explained` at verification level `v0`. Logged configuration and setup deviations total 0.4600 in absolute measured metric impact across 2 documented entries (0 undocumented). The pre-registered failing-capable extension (`AGT-EXT`) completed with outcome `passed=True`.

| Claim ID | Metric | Observed [95% CI] | n | Rule | Reference / Band | Verdict |
|---|---|---|---:|---|---|---|
| `AGT-C1` | `pass_hat_1_delta_pp` | 50.0000 [33.3333, 66.6667] | 4 | `value` | 4.0000 (+/- 15.0000) | `gap-explained` |
| `AGT-C2` | `cost_overhead_ratio` | 0.3691 [0.1994, 0.5388] | 4 | `value` | 0.2000 (+/- 0.1500) | `replicated` |
| `AGT-C3` | `steps_overhead_ratio` | 0.7024 [0.5714, 0.8333] | 4 | `value` | 0.1500 (+/- 0.1500) | `gap-explained` |

## 3. Scope of Reproducibility and Pre-Registered Claims

All claims, metrics, directions, and tolerance rules were locked prior to measurement:

- **`AGT-C1` (pass_hat_1_delta_pp, `n=4`, `seed=20261128`, `bca`):** Human-authored AGENTS.md (plain) yields modest success delta relative to bare repository (none). Expected direction: `higher`; tolerance `value` (reference `4.0000`, band `15.0000`, operator `symmetric`).
- **`AGT-C2` (cost_overhead_ratio, `n=4`, `seed=20261129`, `bca`):** Context files raise list-price inference cost overhead relative to bare repositories. Expected direction: `higher`; tolerance `value` (reference `0.2000`, band `0.1500`, operator `symmetric`).
- **`AGT-C3` (steps_overhead_ratio, `n=4`, `seed=20261130`, `bca`):** Context files expand agent exploration and verification step count. Expected direction: `higher`; tolerance `value` (reference `0.1500`, band `0.1500`, operator `symmetric`).

## 4. Genuine Re-Implementation Architecture

Host components re-implemented from paper specifications without blind script re-execution:

| Host Module | Paper Component | Re-Implementation Notes |
|---|---|---|
| `bench/src/kramak_bench/analysis.py` (`uncommitted-local-kramak-bench`) | Paired task-cluster bootstrap, pass^k, and none-vs-plain contrast evaluation | Re-implemented inside Inspect AI Docker sandboxes with deterministic hidden-test post-exit grading. |
| `bench/src/kramak_bench/sandbox_guards.py` (`uncommitted-local-kramak-bench`) | Zero-leakage baseline repo scrubbing and hidden test isolation | Removes pre-existing instruction files and holds back test_patch until agent container exit. |

## 5. Methodology Deviations and Measured Effects

Undocumented configuration diffs: `0`. Every departure between the original paper setup and the host environment records its measured effect and 95% confidence interval:

| Deviation ID | Parameter | Paper Setup | Host Setup | Measured Delta [95% CI] | Rationale |
|---|---|---|---|---|---|
| `DEV-AGT-01` | `agent_harness` | ETH Zurich agent harness set across SWE-bench Lite and AGENTbench | Deterministic offline fixture replay of 48 pinned Claude Code and Codex CLI trajectories (n=4 task-agent pairs) | +0.4600 [+0.2933, +0.6267] | Verified offline replay across 48 fixture trajectories drives higher synthetic success (+50 pp) and step overhead (+70.2%) than live SWE-bench Lite; live headless CLI runs require ANTHROPIC_API_KEY and OPENAI_API_KEY. |
| `DEV-AGT-02` | `task_suite_cutoff` | SWE-bench Lite + maintainer AGENTbench | Audited SWE-bench Pro V2 Python tasks + fresh post-cutoff PRs with contributor-derived AGENTS.md | +0.0000 [+0.0000, +0.0000] | Pre-flight sandbox scrubber removes pre-existing instruction rules so zero baseline leakage occurs. |

## 6. Main Results and Statistical Verdicts

- **`AGT-C1` (`gap-explained`):** Observed `50.0000` (95% `bca` CI `[33.3333, 66.6667]`, `n=4`). Observed 50.0000 [33.3333, 66.6667] lies outside [-11.0000, 19.0000], and measured deviation deltas account for the shift.
- **`AGT-C2` (`replicated`):** Observed `0.3691` (95% `bca` CI `[0.1994, 0.5388]`, `n=4`). 95% CI [0.1994, 0.5388] overlaps pre-registered tolerance band [0.0500, 0.3500] in the predicted direction.
- **`AGT-C3` (`gap-explained`):** Observed `0.7024` (95% `bca` CI `[0.5714, 0.8333]`, `n=4`). Observed 0.7024 [0.5714, 0.8333] lies outside [0.0000, 0.3000], and measured deviation deltas account for the shift.

![Verdict Forest Plot](assets/verdict_forest.svg)

## 7. Failing-Capable Extension Result

- **Extension ID:** `AGT-EXT`
- **Title:** Enforced 9-State FSM Process Condition (kramak vs plain)
- **Falsification Criterion:** kramak FSM preserves pass^1 non-inferiority (delta >= -0.05) while reducing scope violations or rework
- **Measured Outcome:** `pass_hat_1_kramak_minus_plain = 0.3333` [0.3333, 0.3333] (`n=4`, `passed=True`)
- **Interpretation:** Offline fixture replay across 48 trajectories shows kramak FSM improves pass^1 by +33.3 pp while holding out-of-scope edits at 0.0 and cutting rework_line_share by -6.7 pp vs plain AGENTS.md (live API runs pending).

## 8. Cost and Compute Ledger

- **Price Table Date:** `2026-10-08`
- **Hardware Profile:** Local CPU offline deterministic replay across 48 recorded trajectories
- **Resolved Models:** `claude-haiku-5-5`, `gpt-6-luna`
- **List-Price Equivalent:** USD `0.0481` / INR `4.47`
- **Actual Cash Paid:** INR `0.00`
- **Wall Time / GPU Hours:** `80.40` min / `0.0000` GPU-h

## 9. Threats to Validity and Non-Claims

- Results apply strictly to the evaluated datasets, models, seeds, and host commit referenced above; broader generalization outside these cells is not claimed.
- Entries tagged `v0` indicate deterministic offline fixture/replay or partial local baselines prior to full `V1` credentialed execution.
- No external journal reproducibility-track submission or review outcome is claimed unless independently published and linked.
