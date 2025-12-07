# ReproLog Agent Instructions

Shared pre-registration protocol, statistical verdict engine, deviation-effect tracker, cost ledger, and TMLR reproducibility report toolkit.

## Commands

- `make setup`: sync the `uv` virtual environment and lockfile
- `make check`: run `ruff`, `pyrefly`, `zizmor`, `gitleaks`, hygiene/ancestry checks, and `pytest`
- `make test`: run offline unit, property, statistical parity, and schema tests
- `make demo`: run end-to-end offline demo over the 3-paper synthetic fixture pack
- `make eval`: verify host manifests, deviation coverage, cost ledgers, and commit pins
- `make report`: render the three TMLR reproducibility reports, summary report, and SVG plots
- `make evidence`: regenerate `evidence.json` and the `README.md` evidence table

## Rules

- Python `>=3.13,<3.15` managed with `uv` (`uv_build`), linted with `ruff`, type-checked with `pyrefly`.
- Keep `PROTOCOL.md` claims and tolerances immutable once pre-registered before host runs.
- Never fabricate verdicts, intervals, commit SHAs, or external journal submissions.
- Keep `.venv/`, binary logs (`.eval`, `.sqlite`, `.db`), files over 200 KB, and secrets out of git.
- Keep zero dependencies on `mlflow`, `litellm`, `modal`, or `kramak` workflow packages.
