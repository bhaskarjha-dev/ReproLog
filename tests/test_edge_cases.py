"""Additional edge-case unit tests for verdicts, deviations, cost, and evidence validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from reprolog.cost import load_prices_table, reconcile_manifest_cost
from reprolog.deviations import audit_deviations
from reprolog.evidence import build_evidence_report
from reprolog.manifest import load_manifest, verify_pre_registration
from reprolog.schemas import (
    ClaimSpec,
    DeviationEntry,
    ReproC2Results,
    SpendLedgerEntry,
    ToleranceRule,
)
from reprolog.verdict import evaluate_claim_verdict, resolve_claim_interval


def test_threshold_le_branches_and_null_symmetric() -> None:
    c_le = ClaimSpec(
        claim_id="C-LE",
        summary="Upper bound threshold claim.",
        metric="fpr",
        metric_kind="rate",
        expected_direction="lower",
        tolerance=ToleranceRule(
            kind="threshold", reference_value=0.03, tolerance_band=0.01, bound_operator="le"
        ),
        observed=0.035,
        ci_low=0.015,
        ci_high=0.055,
        ci_method="wilson",
        n=100,
        seed=1,
    )
    assert evaluate_claim_verdict(c_le, []).verdict == "replicated"

    c_le_fail = c_le.model_copy(update={"observed": 0.08, "ci_low": 0.05, "ci_high": 0.12})
    assert evaluate_claim_verdict(c_le_fail, []).verdict == "not_replicated"

    dev = DeviationEntry(
        deviation_id="D-LE",
        parameter="threshold_calib",
        paper_val="A",
        repro_val="B",
        measured_delta=0.04,
        ci_low=0.01,
        ci_high=0.07,
        explains_claim_ids=["C-LE"],
        rationale="Calibration sample variance.",
    )
    assert evaluate_claim_verdict(c_le_fail, [dev]).verdict == "gap-explained"


def test_resolve_claim_interval_from_samples_and_successes() -> None:
    c_samp = ClaimSpec(
        claim_id="C-SAMP",
        summary="Paired sample claim.",
        metric="delta",
        metric_kind="delta",
        expected_direction="higher",
        tolerance=ToleranceRule(kind="value", reference_value=0.5, tolerance_band=0.2),
        observed=0.0,
        ci_low=0.0,
        ci_high=0.0,
        ci_method="bca",
        n=5,
        seed=7,
        samples_a=[1.0, 1.0, 1.0, 0.5, 0.5],
        samples_b=[0.0, 0.5, 0.5, 0.0, 0.0],
    )
    obs, lo, hi, method = resolve_claim_interval(c_samp)
    assert obs == pytest.approx(0.6)
    assert lo <= obs <= hi
    assert method in {"bca", "percentile"}

    c_rate = ClaimSpec(
        claim_id="C-RATE",
        summary="Rate claim from successes.",
        metric="acc",
        metric_kind="rate",
        expected_direction="higher",
        tolerance=ToleranceRule(
            kind="threshold", reference_value=0.7, tolerance_band=0.05, bound_operator="ge"
        ),
        observed=0.0,
        ci_low=0.0,
        ci_high=0.0,
        ci_method="wilson",
        n=40,
        successes=32,
        seed=7,
    )
    obs_r, lo_r, hi_r, method_r = resolve_claim_interval(c_rate)
    assert obs_r == pytest.approx(0.8)
    assert 0.6 < lo_r < obs_r < hi_r < 1.0
    assert method_r == "wilson"


def test_deviation_audit_flags_invalid_ci_order() -> None:
    m = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    bad_dev = m.deviations[0].model_copy(update={"ci_low": 0.5, "ci_high": -0.5})
    m_bad = m.model_copy(update={"deviations": [bad_dev, *m.deviations[1:]]})
    audit = audit_deviations(m_bad)
    assert audit.passed is False
    assert bad_dev.deviation_id in audit.missing_ci_deviations


def test_cost_unknown_model_and_drift_detection() -> None:
    prices = load_prices_table(Path("prices.yaml"))
    assert prices.compute_cost("unknown-model", input_tokens=1000) == (0.0, 0.0)

    m = load_manifest(Path("tests/fixtures/manifests/kramak_bench.yaml"))
    inflated = [
        SpendLedgerEntry(
            date="2026-01-18",
            repro_id="kramak_bench",
            model_id="claude-haiku-5-5",
            input_tokens=1000,
            cached_tokens=0,
            output_tokens=1000,
            gpu_hours=0.0,
            wall_minutes=0.5,
            list_cost_usd=10.0,
            list_cost_inr=845.0,
            cash_paid_inr=0.0,
        )
    ]
    rec = reconcile_manifest_cost(m, inflated)
    assert rec.matched is False
    assert rec.drift_inr > 100.0


def test_evidence_fails_closed_on_missing_artifact(tmp_path: Path) -> None:
    m = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    st = verify_pre_registration(m, protocol_path=Path("PROTOCOL.md"))
    res_json = tmp_path / "missing" / "results.json"
    c2 = ReproC2Results(
        suite="reprolog_holdout",
        repro_id="holdout",
        paper_arxiv=m.paper_arxiv,
        host_repo=m.host_repo,
        pinned_commit=m.pinned_commit,
        protocol_sha256=m.protocol_sha256,
        pre_registration_verified=True,
        verification_level="v0",
        generated_at="2026-01-18T00:00:00Z",
        overall_verdict="replicated",
        claim_verdicts=[evaluate_claim_verdict(m.claims[0], m.deviations)],
        extension_result={
            "extension_id": m.extension.extension_id,
            "title": m.extension.title,
            "metric_name": m.extension.metric_name,
            "observed": m.extension.observed,
            "ci_low": m.extension.ci_low,
            "ci_high": m.extension.ci_high,
            "n": m.extension.n,
            "passed": m.extension.passed,
            "summary": m.extension.summary,
        },  # type: ignore[arg-type]
        deviations_measured_total_delta=0.2,
        cost={
            "list_cost_usd": 0.0,
            "list_cost_inr": 0.0,
            "cash_paid_inr": 0.0,
            "wall_minutes": 0.4,
            "gpu_hours": 0.0,
        },  # type: ignore[arg-type]
    )
    (tmp_path / "PROTOCOL.md").write_text("proto\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="missing artifact"):
        build_evidence_report(
            [(m, c2, st, res_json)],
            repo_root=tmp_path,
            schema_path=Path("contracts/c8_evidence.schema.json"),
            out_json=tmp_path / "evidence.json",
            readme_path=tmp_path / "README.md",
        )
