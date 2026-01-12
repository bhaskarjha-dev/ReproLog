# ReproLog Architecture

ReproLog enforces a single pre-registered reproducibility methodology (`PROTOCOL.md`) across three hosted paper reproductions (`Holdout`, `Kramak Bench`, and `ProbeScope`) while remaining 100% testable and compilable offline.

## System Data Flow

```mermaid
flowchart TB
  PRT["PROTOCOL.md (claims, tolerances, rules)"] --> MAN["manifest.py (pre-registration & SHA lock)"]
  MAN --> VER["verdict.py (Wilson, 10k bootstrap, Spearman, 3-verdict rules)"]
  MAN --> DEV["deviations.py (0 undocumented diffs + measured delta)"]
  MAN --> CST["cost.py (prices.yaml + spend.csv ledger)"]
  LNK["links.py (40-char SHA & derived_from verifier)"] --> REP["report.py (TMLR reports + SVG plots)"]
  VER --> REP
  DEV --> REP
  CST --> REP
  REP --> EVD["evidence.py (Contract C8 evidence.json + README table)"]
```

## Module Responsibilities

- `src/reprolog/schemas.py`: Strict Pydantic v2 data models (`ReproManifest`, `ClaimSpec`, `ToleranceRule`, `DeviationEntry`, `ExtensionResult`, `CostLedgerEntry`, `ClaimVerdict`, `ReproResults`, `EvidenceReport`).
- `src/reprolog/manifest.py`: Manifest loader, canonical SHA-256 locks (`protocol_sha256`, `claims_tolerance_sha256`), and git ancestry verification (`git merge-base --is-ancestor`).
- `src/reprolog/verdict.py`: Wilson 95% confidence intervals, `10,000`-draw paired/cluster bootstrap (`BCa` with deterministic `percentile` fallback), Spearman rank correlation with bootstrap CI, and deterministic `replicated` / `gap-explained` / `not_replicated` classification.
- `src/reprolog/deviations.py`: Config/paper parameter diff validator ensuring zero undocumented discrepancies and aggregating measured deviation effects.
- `src/reprolog/cost.py`: Dated `prices.yaml` + `spend.csv` cost accounting separating list-price API/GPU equivalents from actual cash expenditure.
- `src/reprolog/links.py`: Immutable 40-char host commit SHA validation, `derived_from` SHA-256 lineage checking, and optional sibling workspace inspection.
- `src/reprolog/adapters/`: Thin normalizers importing committed outputs from `Holdout` (`arXiv:2604.19298`), `Kramak Bench` (`arXiv:2602.11988`), and `ProbeScope` (`arXiv:2406.00799`).
- `src/reprolog/report.py`: Deterministic TMLR Reproducibility Certification Markdown renderer and matplotlib SVG chart builder.
- `src/reprolog/evidence.py`: Contract C8 `evidence.json` compiler and `README.md` evidence table updater.
