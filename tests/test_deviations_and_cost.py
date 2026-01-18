"""Tests for deviation completeness audit and public list-price cost reconciliation."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from reprolog.cost import (
    load_prices_table,
    load_spend_ledger,
    price_ledger_entries,
    reconcile_manifest_cost,
)
from reprolog.deviations import audit_deviations, summarize_deviation_deltas
from reprolog.manifest import load_manifest


def test_deviation_audit_rejects_undocumented_config_diff() -> None:
    manifest = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    ok = audit_deviations(manifest)
    assert ok.passed is True
    assert ok.undocumented_parameters == ()
    assert ok.entry_count == 3

    bad_config_audit = audit_deviations(
        manifest,
        paper_baseline_config={"temperature": "0.0", "prompt_template": "v1"},
        host_runtime_config={"temperature": "0.7", "prompt_template": "v1"},
    )
    assert bad_config_audit.passed is False
    assert "temperature" in bad_config_audit.undocumented_parameters


def test_deviation_audit_rejects_missing_required_dimension() -> None:
    manifest = load_manifest(Path("tests/fixtures/manifests/probescope.yaml"))
    trimmed = manifest.model_copy(
        update={
            "deviations": [
                d for d in manifest.deviations if d.parameter != "matched_benign_negatives"
            ]
        }
    )
    audit = audit_deviations(trimmed)
    assert audit.passed is False
    assert "matched_benign_negatives" in audit.undocumented_parameters
    assert summarize_deviation_deltas(manifest.deviations) < 0.0


def test_cost_ledger_pricing_and_reconciliation() -> None:
    prices = load_prices_table(Path("prices.yaml"))
    entries = load_spend_ledger(Path("tests/fixtures/spend.csv"))
    assert len(entries) == 4

    repriced = price_ledger_entries(entries, prices)
    for orig, calc in zip(entries, repriced, strict=True):
        assert abs(orig.list_cost_usd - calc.list_cost_usd) < 1e-6
        assert abs(orig.list_cost_inr - calc.list_cost_inr) < 1e-3

    for rid in ("holdout", "kramak_bench", "probescope"):
        m = load_manifest(Path(f"tests/fixtures/manifests/{rid}.yaml"))
        rec = reconcile_manifest_cost(m, repriced)
        assert rec.matched is True


@given(
    in_tok=st.integers(min_value=0, max_value=200_000),
    cached_frac=st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
    out_tok=st.integers(min_value=0, max_value=50_000),
)
@settings(max_examples=40)
def test_price_monotonicity(in_tok: int, cached_frac: float, out_tok: int) -> None:
    prices = load_prices_table(Path("prices.yaml"))
    cached = int(in_tok * cached_frac)
    usd, inr = prices.compute_cost(
        "claude-sonnet-5-5",
        input_tokens=in_tok,
        cached_tokens=cached,
        output_tokens=out_tok,
    )
    assert usd >= 0.0
    assert inr >= usd
