# ReproLog Summary Report

Consolidated TMLR-format reproducibility status across Holdout, Kramak Bench, and ProbeScope.

| Reproduction | Paper | Host Commit | Level | Overall Verdict | Extension Outcome | List INR / Cash INR | Report |
|---|---|---|---|---|---|---:|---|
| `holdout` | `arXiv:2604.19298` | `uncommitted-local-holdout` | `v0` | `gap-explained` | IFB-EXT: 1.000 (passed=True) | 0.00 / 0.00 | [holdout.md](../reports/holdout.md) |
| `kramak_bench` | `arXiv:2602.11988` | `uncommitted-local-kramak-bench` | `v0` | `gap-explained` | AGT-EXT: 0.333 (passed=True) | 4.47 / 0.00 | [kramak-bench.md](../reports/kramak-bench.md) |
| `probescope` | `arXiv:2406.00799` | `uncommitted-local-probescope` | `v0` | `replicated` | TDR-EXT: 0.996 (passed=True) | 0.00 / 0.00 | [probescope.md](../reports/probescope.md) |

![ReproLog Verdict Forest](../reports/assets/verdict_forest.svg)

![ReproLog Deviations and Cost](../reports/assets/deviations_cost_summary.svg)

## Explicit Non-Claims

- Replications verify pre-registered cells and logged host setups; universal scale generalization is not claimed.
- No un-submitted or un-accepted journal reproducibility track outcome is claimed.
- ReproLog itself is built with `AGENTS.md`, ADRs, and deterministic tests without any `Kramak` workflow dependency.
