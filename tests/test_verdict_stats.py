"""Unit and Hypothesis property tests for Wilson CIs, bootstrap, Spearman, and 3-verdict rules."""

from __future__ import annotations

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from reprolog.schemas import ClaimSpec, DeviationEntry, ToleranceRule
from reprolog.verdict import (
    aggregate_overall_verdict,
    cluster_bootstrap_ci,
    evaluate_claim_verdict,
    paired_bootstrap_ci,
    spearman_with_bootstrap_ci,
    wilson_interval,
)


def _make_claim(
    *,
    kind: str = "value",
    ref: float = 0.04,
    band: float = 0.15,
    op: str = "symmetric",
    obs: float = 0.04,
    ci_low: float = -0.02,
    ci_high: float = 0.10,
    direction: str = "higher",
) -> ClaimSpec:
    return ClaimSpec(
        claim_id="TEST-C1",
        summary="Test claim summary for statistical adjudication.",
        metric="test_metric",
        metric_kind="delta",
        expected_direction=direction,  # type: ignore[arg-type]
        tolerance=ToleranceRule(
            kind=kind,  # type: ignore[arg-type]
            reference_value=ref,
            tolerance_band=band,
            bound_operator=op,  # type: ignore[arg-type]
        ),
        observed=obs,
        ci_low=ci_low,
        ci_high=ci_high,
        ci_method="bca",
        n=30,
        seed=42,
    )


def test_wilson_known_values() -> None:
    w0 = wilson_interval(0, 20)
    assert w0.estimate == 0.0
    assert w0.ci_low == 0.0
    assert 0.15 <= w0.ci_high <= 0.18

    w_full = wilson_interval(20, 20)
    assert w_full.estimate == 1.0
    assert 0.82 <= w_full.ci_low <= 0.86
    assert w_full.ci_high == 1.0

    w_half = wilson_interval(50, 100)
    assert math.isclose(w_half.estimate, 0.5, abs_tol=1e-6)
    assert math.isclose(w_half.ci_low, 0.4038, abs_tol=0.002)
    assert math.isclose(w_half.ci_high, 0.5962, abs_tol=0.002)


def test_paired_and_cluster_bootstrap_determinism() -> None:
    a = [1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0]
    b = [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]
    ci1 = paired_bootstrap_ci(a, b, n_resamples=1000, seed=123)
    ci2 = paired_bootstrap_ci(a, b, n_resamples=1000, seed=123)
    assert ci1 == ci2
    assert ci1.ci_low <= ci1.estimate <= ci1.ci_high

    deg = paired_bootstrap_ci([0.5, 0.5, 0.5], n_resamples=1000)
    assert deg.method == "degenerate"
    assert deg.ci_low == deg.ci_high == 0.5

    cl = cluster_bootstrap_ci(
        [1.0, 1.0, 0.0, 0.0, 1.0, 0.0], ["d1", "d1", "d2", "d2", "d3", "d3"], n_resamples=500
    )
    assert cl.method == "cluster_percentile"
    assert 0.0 <= cl.ci_low <= cl.estimate <= cl.ci_high <= 1.0


def test_spearman_bootstrap_ci() -> None:
    est, pval = spearman_with_bootstrap_ci(
        [0.9, 0.8, 0.7, 0.6, 0.5], [0.1, 0.2, 0.3, 0.4, 0.5], n_resamples=500
    )
    assert math.isclose(est.estimate, -1.0, abs_tol=1e-6)
    assert pval < 0.05


def test_verdict_three_states_for_value_threshold_and_null() -> None:
    # Value rule: replicated vs gap-explained vs not_replicated
    v_rep = evaluate_claim_verdict(
        _make_claim(kind="value", ref=0.04, band=0.15, obs=0.10, ci_low=0.01, ci_high=0.19), []
    )
    assert v_rep.verdict == "replicated"

    dev = DeviationEntry(
        deviation_id="D1",
        parameter="model_family",
        paper_val="A",
        repro_val="B",
        measured_delta=-0.25,
        ci_low=-0.30,
        ci_high=-0.20,
        explains_claim_ids=["TEST-C1"],
        rationale="Model capacity shift measured.",
    )
    v_gap = evaluate_claim_verdict(
        _make_claim(kind="value", ref=0.04, band=0.15, obs=-0.20, ci_low=-0.28, ci_high=-0.12),
        [dev],
    )
    assert v_gap.verdict == "gap-explained"

    v_not = evaluate_claim_verdict(
        _make_claim(kind="value", ref=0.04, band=0.15, obs=-0.20, ci_low=-0.28, ci_high=-0.12),
        [],
    )
    assert v_not.verdict == "not_replicated"

    # Threshold rule: >= floor
    t_rep = evaluate_claim_verdict(
        _make_claim(
            kind="threshold", ref=0.90, band=0.05, op="ge", obs=0.88, ci_low=0.83, ci_high=0.93
        ),
        [],
    )
    assert t_rep.verdict == "replicated"
    t_not = evaluate_claim_verdict(
        _make_claim(
            kind="threshold", ref=0.90, band=0.05, op="ge", obs=0.72, ci_low=0.65, ci_high=0.79
        ),
        [],
    )
    assert t_not.verdict == "not_replicated"

    # Null rule: upper bound <= band
    n_rep = evaluate_claim_verdict(
        _make_claim(
            kind="null",
            ref=-0.27,
            band=0.45,
            op="le",
            obs=0.10,
            ci_low=-0.50,
            ci_high=0.65,
            direction="null_or_non_sig",
        ),
        [],
    )
    assert n_rep.verdict == "replicated"
    n_not = evaluate_claim_verdict(
        _make_claim(
            kind="null",
            ref=0.0,
            band=0.10,
            op="symmetric",
            obs=0.35,
            ci_low=0.25,
            ci_high=0.45,
            direction="null_or_non_sig",
        ),
        [],
    )
    assert n_not.verdict == "not_replicated"

    assert aggregate_overall_verdict([v_rep, v_gap]) == "gap-explained"
    assert aggregate_overall_verdict([v_rep, v_gap, v_not]) == "not_replicated"
    assert aggregate_overall_verdict([v_rep]) == "replicated"


@given(
    n=st.integers(min_value=1, max_value=500),
    k=st.integers(min_value=0, max_value=500),
)
@settings(max_examples=50)
def test_wilson_bounds_invariant(n: int, k: int) -> None:
    s = k % (n + 1)
    iv = wilson_interval(s, n)
    assert 0.0 <= iv.ci_low <= iv.estimate <= iv.ci_high <= 1.0


@given(
    vals=st.lists(
        st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
        min_size=3,
        max_size=25,
    ),
)
@settings(max_examples=30, deadline=None)
def test_bootstrap_bounds_contain_estimate(vals: list[float]) -> None:
    iv = paired_bootstrap_ci(vals, n_resamples=300, seed=7)
    assert iv.ci_low <= iv.estimate + 1e-5
    assert iv.estimate - 1e-5 <= iv.ci_high


def test_wilson_rejects_invalid_counts() -> None:
    with pytest.raises(ValueError, match="successes"):
        wilson_interval(11, 10)
