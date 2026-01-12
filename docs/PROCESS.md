# Engineering Process

## Development Methodology

ReproLog is built using specification-first and test-first engineering governed directly by [AGENTS.md](../AGENTS.md), Architecture Decision Records (`docs/adr/`), `PROTOCOL.md`, and automated CI verification gates (`make check`). Development relies exclusively on standard Python tooling (`uv`, `ruff`, `pyrefly`, `pytest`, `hypothesis`, `zizmor`, `gitleaks`) with zero `Kramak` workflow dependency, zero `MLflow`, zero `LiteLLM`, and zero `Modal`.

## Core Modules Designed for Manual Review

Two pure-Python/SciPy verification modules form the integrity boundary and are structured with narrow, deterministic interfaces for line-by-line manual review:

- **Pre-Registration & SHA Lock Verifier:** `src/reprolog/manifest.py`
- **Statistical Verdict & Interval Engine:** `src/reprolog/verdict.py`

Both modules are verified directly by known-answer unit checks, SciPy parity comparisons, temporary git-repository ancestry tests, and Hypothesis property tests:

```bash
uv run --no-sync pytest tests/test_manifest_preregistration.py tests/test_verdict_stats.py
```

## Verification Gates

Every change passes:

- `uv lock --check`
- `uv run --no-sync ruff format --check src tests scripts` and `ruff check src tests scripts`
- `uv run --no-sync pyrefly check`
- `uv run --no-sync zizmor .github`
- `uv run --no-sync python scripts/hygiene_check.py` (secret scan via `gitleaks`, size limits, doc style, privacy exclusions)
- `uv run --no-sync pytest`
- `uv run --no-sync reprolog demo`
