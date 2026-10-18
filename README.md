# ReproLog

A shared pre-registered reproducibility protocol (`PROTOCOL.md`), statistical verdict engine, deviation-effect tracker, cost ledger, and TMLR-format report generator across three hosted paper reproductions (`Holdout`, `Kramak Bench`, and `ProbeScope`).

## Evidence Summary

<!-- BEGIN_EVIDENCE -->
| Claim | Metric | Value [CI] | n | Level | Method | Command | Artifact |
|---|---|---|---:|:---:|---|---|---|
| Pre-registered PROTOCOL.md lock and 0 undocumented deviations | Pre-reg lock / Undocumented diffs | 3/3 locked; 0 undocumented | 3 | `v0` | PROTOCOL.md SHA-256 + deviation audit | `make check` | [PROTOCOL.md](PROTOCOL.md) |
| arXiv:2604.19298 in Holdout + IFB-EXT | spearman_rho & cohens_kappa | gap-explained: 0.600 [0.232, 0.841]; ext=1.000; dev=1.514 | 6 | `v0` | PROTOCOL.md (spearman_bootstrap) | `uv run python scripts/repro_indiafinbench.py` | [results.json](results/holdout/results.json) |
| arXiv:2602.11988 in Kramak Bench + AGT-EXT | pass_hat_1_delta_pp & pass_hat_1_kramak_minus_plain | gap-explained: 50.000 [33.333, 66.667]; ext=0.333; dev=0.460 | 4 | `v0` | PROTOCOL.md (bca) | `uv run kramak-bench demo && uv run kramak-bench rescore` | [results.json](results/kramak_bench/results.json) |
| arXiv:2406.00799 in ProbeScope + TDR-EXT | roc_auc & matched_neg_auroc | replicated: 1.000 [1.000, 1.000]; ext=0.996; dev=0.014 | 160 | `v0` | PROTOCOL.md (stratified_bootstrap) | `uv run probescope repro-first --live 0` | [results.json](results/probescope/results.json) |
| TMLR reproducibility reports and pinned host references | Valid TMLR reports / Pinned SHAs | 3/3 TMLR reports; 0/3 40-char SHAs | 3 | `v0` | TMLR renderer + link verifier | `make report` | [report.md](docs/report.md) |
<!-- END_EVIDENCE -->
