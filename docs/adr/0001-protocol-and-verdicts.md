# ADR-0001: Pre-Registration Protocol and 3-Verdict Statistics

- **Status:** Accepted
- **Date:** 2025-12-11

## Context

Paper reproductions fail silently when thresholds shift after results are inspected, when binary or clustered outcomes omit uncertainty intervals, or when discrepancies are hand-waved without measuring their directional impact.

## Decision

1. Lock every paper's `claims[]`, `tolerance` rules (`value`, `threshold`, or `null`), `extension`, and `protocol_sha256` in a structured manifest before run 1, verified by `git merge-base --is-ancestor` (or explicit working-tree pre-commit digest mode when uncommitted).
2. Classify each claim strictly into `replicated`, `gap-explained`, or `not_replicated` using Wilson intervals for binary proportions and `10,000`-draw paired/cluster bootstrap (`BCa` with deterministic `percentile` fallback) instead of post-hoc TOST equivalence tests.
3. Require zero undocumented parameter differences (`deviations[]` must supply measured impact and rationale for every departure from the paper setup).

## Revisit Trigger

Update `ToleranceRule` in `src/reprolog/schemas.py` and `contracts/repro_manifest.schema.json` if a new hosted paper requires survival curves or multi-class calibration intervals.
