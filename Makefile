.PHONY: setup check test demo eval report evidence

setup:
	uv sync --dev
	uv lock --check

test:
	uv run --no-sync pytest

check:
	uv lock --check
	uv run --no-sync ruff format --check src tests scripts
	uv run --no-sync ruff check src tests scripts
	uv run --no-sync pyrefly check
	uv run --no-sync zizmor .github
	uv run --no-sync python scripts/hygiene_check.py
	uv run --no-sync pytest

demo:
	uv run --no-sync reprolog demo

eval:
	uv run --no-sync reprolog eval

report:
	uv run --no-sync reprolog report

evidence:
	uv run --no-sync reprolog evidence
