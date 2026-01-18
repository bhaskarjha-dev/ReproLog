# ADR-0003: TMLR Reproducibility Reports, SVG Plots, and Contract C8

- **Status:** Accepted
- **Date:** 2026-02-01

## Context

Human reviewers need standardized technical writeups that present claims, re-implementation details, measured deviations, failing-capable extension outcomes, and compute costs consistently across all three papers, backed by machine-readable provenance.

## Decision

1. Render per-paper reports (`reports/holdout.md`, `reports/kramak-bench.md`, `reports/probescope.md`) from a single deterministic TMLR Reproducibility Certification template driven strictly by validated `ReproResults` JSON and `ReproManifest` YAML.
2. Generate crisp, deterministic vector charts (`reports/assets/*.svg`) via `matplotlib` under fixed DPI/layout settings (`svg.hashsalt` fixed for byte-identical SVG output across runs).
3. Emit `evidence.json` validated against `contracts/c8_evidence.schema.json` and update `README.md` solely via `make evidence`, keeping any un-submitted external journal track completely absent until real.

## Revisit Trigger

Extend `src/reprolog/report.py` sections if TMLR updates its official Reproducibility Certification checklist.
