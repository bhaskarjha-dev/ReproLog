# ADR-0002: Standalone Host Decoupling and Synthetic 3-Paper Fixtures

- **Status:** Accepted
- **Date:** 2026-01-10

## Context

Each reproduction executes inside its natural host repository (`Holdout`, `Kramak Bench`, `ProbeScope`) across independent waves and hardware/API constraints, while ReproLog's test suite and CI must remain 100% standalone without cloning sibling repositories.

## Decision

1. Embed Draft 2020-12 JSON Schemas (`contracts/repro_manifest.schema.json`, `contracts/c2_results.schema.json`, `contracts/c8_evidence.schema.json`) directly inside `reprolog/`.
2. Ship deterministic 3-paper synthetic manifests and sample fixtures under `tests/fixtures/` so `make test`, `make demo`, `make report`, and `make evidence` execute end to end on CPU in under two minutes with zero network or sibling checkout dependencies.
3. Isolate sibling readers under `src/reprolog/adapters/` (`holdout.py`, `kramak_bench.py`, `probescope.py`) and explicitly label offline fixture baselines (`v0`) versus live local/cloud host executions (`V1`) without ever inventing un-run outcomes.

## Revisit Trigger

Adjust host adapter paths if `Holdout`, `Kramak Bench`, or `ProbeScope` reorganize their `results/` output directories.
