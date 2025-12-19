"""Statistical verdict engine: Wilson CIs, 10k paired/cluster bootstrap, Spearman, 3-verdict rules."""

from __future__ import annotations

import math
import warnings
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.stats import DegenerateDataWarning, bootstrap, spearmanr

from reprolog.schemas import (
    ClaimSpec,
    ClaimVerdict,
    DeviationEntry,
    VerdictKind,
)


@dataclass(frozen=True)
class IntervalEstimate:
    """Point estimate with lower/upper 95% bounds and method provenance."""

    estimate: float
    ci_low: float
    ci_high: float
    method: str
    resamples: int


def wilson_interval(successes: int, n: int, confidence: float = 0.95) -> IntervalEstimate:
    """Compute exact Wilson score confidence interval for a binomial proportion."""
    if n < 1:
        raise ValueError(f"n must be >= 1, got {n}")
    if successes < 0 or successes > n:
        raise ValueError(f"successes ({successes}) must be in [0, {n}]")
    if not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence ({confidence}) must be in (0, 1)")

    from scipy.stats import norm

    z = float(norm.ppf(0.5 + confidence / 2.0))
    p = successes / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) / n) + (z2 / (4.0 * n * n)))) / denom
    low = max(0.0, center - half)
    high = min(1.0, center + half)
    return IntervalEstimate(
        estimate=round(p, 6),
        ci_low=round(low, 6),
        ci_high=round(high, 6),
        method="wilson",
        resamples=0,
    )


def paired_bootstrap_ci(
    values_a: Sequence[float],
    values_b: Sequence[float] | None = None,
    *,
    n_resamples: int = 10_000,
    confidence: float = 0.95,
    seed: int = 42,
) -> IntervalEstimate:
    """Compute 10,000-draw paired BCa bootstrap CI with deterministic percentile fallback."""
    arr_a = np.asarray(values_a, dtype=float)
    if values_b is not None:
        arr_b = np.asarray(values_b, dtype=float)
        if arr_a.shape != arr_b.shape:
            raise ValueError(f"Paired arrays must match in length: {arr_a.shape} != {arr_b.shape}")
        sample = arr_a - arr_b
    else:
        sample = arr_a

    if sample.size == 0:
        raise ValueError("Cannot compute bootstrap CI on empty array")

    est = float(np.mean(sample))
    if sample.size == 1 or float(np.ptp(sample)) == 0.0:
        val = round(est, 6)
        return IntervalEstimate(
            estimate=val,
            ci_low=val,
            ci_high=val,
            method="degenerate",
            resamples=n_resamples,
        )

    def _mean(x: np.ndarray, axis: int = -1) -> np.ndarray:
        return np.mean(x, axis=axis)

    rng = np.random.default_rng(seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DegenerateDataWarning)
        warnings.simplefilter("ignore", RuntimeWarning)
        res = bootstrap(
            (sample,),
            _mean,
            n_resamples=n_resamples,
            confidence_level=confidence,
            method="BCa",
            random_state=rng,
        )
        low = float(res.confidence_interval.low)
        high = float(res.confidence_interval.high)

    if math.isfinite(low) and math.isfinite(high) and low <= high:
        return IntervalEstimate(
            estimate=round(est, 6),
            ci_low=round(low, 6),
            ci_high=round(high, 6),
            method="bca",
            resamples=n_resamples,
        )

    rng_fb = np.random.default_rng(seed)
    res_pct = bootstrap(
        (sample,),
        _mean,
        n_resamples=n_resamples,
        confidence_level=confidence,
        method="percentile",
        random_state=rng_fb,
    )
    return IntervalEstimate(
        estimate=round(est, 6),
        ci_low=round(float(res_pct.confidence_interval.low), 6),
        ci_high=round(float(res_pct.confidence_interval.high), 6),
        method="percentile",
        resamples=n_resamples,
    )


def cluster_bootstrap_ci(
    values: Sequence[float],
    clusters: Sequence[str | None],
    *,
    n_resamples: int = 10_000,
    confidence: float = 0.95,
    seed: int = 42,
) -> IntervalEstimate:
    """Compute cluster-level percentile bootstrap CI preserving within-document correlation."""
    if len(values) != len(clusters):
        raise ValueError("values and clusters must have identical lengths")
    if not values:
        raise ValueError("Cannot compute cluster bootstrap on empty input")

    grouped: dict[str, list[float]] = {}
    for idx, (val, cid) in enumerate(zip(values, clusters, strict=True)):
        key = cid if cid is not None else f"__item_{idx}"
        grouped.setdefault(key, []).append(float(val))

    if len(grouped) == len(values):
        return paired_bootstrap_ci(
            values, n_resamples=n_resamples, confidence=confidence, seed=seed
        )

    cluster_arrays = [np.asarray(v, dtype=float) for v in grouped.values()]
    n_clusters = len(cluster_arrays)
    est = float(np.mean(np.asarray(values, dtype=float)))
    if n_clusters == 1:
        val = round(est, 6)
        return IntervalEstimate(
            estimate=val,
            ci_low=val,
            ci_high=val,
            method="degenerate",
            resamples=n_resamples,
        )

    rng = np.random.default_rng(seed)
    boot_means = np.empty(n_resamples, dtype=float)
    for b in range(n_resamples):
        picked = rng.integers(0, n_clusters, size=n_clusters)
        drawn = np.concatenate([cluster_arrays[i] for i in picked])
        boot_means[b] = float(np.mean(drawn))

    alpha = 1.0 - confidence
    low = float(np.quantile(boot_means, alpha / 2.0))
    high = float(np.quantile(boot_means, 1.0 - alpha / 2.0))
    return IntervalEstimate(
        estimate=round(est, 6),
        ci_low=round(low, 6),
        ci_high=round(high, 6),
        method="cluster_percentile",
        resamples=n_resamples,
    )


def spearman_with_bootstrap_ci(
    scores_a: Sequence[float],
    scores_b: Sequence[float],
    *,
    n_resamples: int = 10_000,
    confidence: float = 0.95,
    seed: int = 42,
) -> tuple[IntervalEstimate, float]:
    """Compute Spearman rank correlation rho, p-value, and paired bootstrap 95% CI."""
    if len(scores_a) != len(scores_b) or len(scores_a) < 2:
        raise ValueError("scores_a and scores_b must have equal length >= 2")

    arr_a = np.asarray(scores_a, dtype=float)
    arr_b = np.asarray(scores_b, dtype=float)
    res = spearmanr(arr_a, arr_b)
    rho = float(res.statistic)  # type: ignore[union-attr]
    pval = float(res.pvalue)  # type: ignore[union-attr]
    if math.isnan(rho):
        rho = 0.0
    if math.isnan(pval):
        pval = 1.0

    rng = np.random.default_rng(seed)
    n = len(arr_a)
    boot_vals: list[float] = []
    for _ in range(n_resamples):
        idx = rng.integers(0, n, size=n)
        sub_a = arr_a[idx]
        sub_b = arr_b[idx]
        if float(np.ptp(sub_a)) == 0.0 or float(np.ptp(sub_b)) == 0.0:
            boot_vals.append(0.0)
            continue
        r_b = float(spearmanr(sub_a, sub_b).statistic)  # type: ignore[union-attr]
        boot_vals.append(0.0 if math.isnan(r_b) else r_b)

    alpha = 1.0 - confidence
    low = float(np.quantile(boot_vals, alpha / 2.0))
    high = float(np.quantile(boot_vals, 1.0 - alpha / 2.0))
    return (
        IntervalEstimate(
            estimate=round(rho, 6),
            ci_low=round(low, 6),
            ci_high=round(high, 6),
            method="spearman_bootstrap",
            resamples=n_resamples,
        ),
        round(pval, 6),
    )


def _has_explaining_deviation(claim_id: str, deviations: Sequence[DeviationEntry]) -> bool:
    for dev in deviations:
        if (claim_id in dev.explains_claim_ids or not dev.explains_claim_ids) and abs(
            dev.measured_delta
        ) > 0.0:
            return True
    return False


def resolve_claim_interval(claim: ClaimSpec) -> tuple[float, float, float, str]:
    """Compute or verify claim point estimate and 95% CI from embedded samples when supplied."""
    if claim.samples_a is not None and len(claim.samples_a) >= 2:
        ci = paired_bootstrap_ci(
            claim.samples_a,
            claim.samples_b,
            n_resamples=10_000,
            seed=claim.seed,
        )
        return ci.estimate, ci.ci_low, ci.ci_high, ci.method
    if claim.successes is not None and claim.metric_kind == "rate":
        ci = wilson_interval(claim.successes, claim.n)
        return ci.estimate, ci.ci_low, ci.ci_high, ci.method
    return claim.observed, claim.ci_low, claim.ci_high, claim.ci_method


def evaluate_claim_verdict(
    claim: ClaimSpec,
    deviations: Sequence[DeviationEntry],
) -> ClaimVerdict:
    """Adjudicate a claim under pre-registered value/threshold/null rules (zero TOST)."""
    obs, ci_low, ci_high, ci_method = resolve_claim_interval(claim)
    if ci_low > ci_high:
        raise ValueError(f"Invalid CI for claim {claim.claim_id}: [{ci_low}, {ci_high}]")

    rule = claim.tolerance
    ref = rule.reference_value
    band = rule.tolerance_band
    has_gap_dev = _has_explaining_deviation(claim.claim_id, deviations)

    verdict: VerdictKind
    rationale: str

    if rule.kind == "value":
        band_low = ref - band
        band_high = ref + band
        within_band = band_low <= obs <= band_high
        overlaps_band = not (ci_high < band_low or ci_low > band_high)
        direction_ok = True
        if claim.expected_direction == "higher":
            direction_ok = obs >= 0.0 or overlaps_band
        elif claim.expected_direction == "lower":
            direction_ok = obs <= 0.0 or overlaps_band

        if within_band and direction_ok:
            verdict = "replicated"
            rationale = (
                f"Point estimate {obs:.4f} falls within pre-registered band "
                f"[{band_low:.4f}, {band_high:.4f}]."
            )
        elif overlaps_band and direction_ok:
            verdict = "replicated"
            rationale = (
                f"95% CI [{ci_low:.4f}, {ci_high:.4f}] overlaps pre-registered tolerance band "
                f"[{band_low:.4f}, {band_high:.4f}] in the predicted direction."
            )
        elif has_gap_dev:
            verdict = "gap-explained"
            rationale = (
                f"Observed {obs:.4f} [{ci_low:.4f}, {ci_high:.4f}] lies outside "
                f"[{band_low:.4f}, {band_high:.4f}], and measured deviation deltas account for the shift."
            )
        else:
            verdict = "not_replicated"
            rationale = (
                f"Observed {obs:.4f} [{ci_low:.4f}, {ci_high:.4f}] falls outside tolerance band "
                f"[{band_low:.4f}, {band_high:.4f}] with no measured deviation explaining the gap."
            )

    elif rule.kind == "threshold":
        if rule.bound_operator == "le":
            limit = ref + band
            if obs <= limit and ci_low <= limit:
                verdict = "replicated"
                rationale = f"Observed {obs:.4f} satisfies upper threshold <= {limit:.4f}."
            elif has_gap_dev:
                verdict = "gap-explained"
                rationale = (
                    f"Observed {obs:.4f} exceeds upper threshold {limit:.4f}; "
                    f"logged deviations quantify the shift."
                )
            else:
                verdict = "not_replicated"
                rationale = (
                    f"Observed {obs:.4f} exceeds upper threshold {limit:.4f} "
                    f"without an attributed deviation mechanism."
                )
        else:
            floor = ref - band
            if obs >= floor and ci_high >= floor:
                verdict = "replicated"
                rationale = f"Observed {obs:.4f} satisfies threshold floor >= {floor:.4f}."
            elif has_gap_dev:
                verdict = "gap-explained"
                rationale = (
                    f"Observed {obs:.4f} [{ci_low:.4f}, {ci_high:.4f}] falls below floor {floor:.4f}; "
                    f"measured deviation deltas explain the attenuation."
                )
            else:
                verdict = "not_replicated"
                rationale = (
                    f"Observed {obs:.4f} [{ci_low:.4f}, {ci_high:.4f}] falls below floor {floor:.4f} "
                    f"with no explaining deviation recorded."
                )

    else:  # rule.kind == "null"
        if rule.bound_operator == "le":
            if obs <= band:
                verdict = "replicated"
                rationale = (
                    f"Observed {obs:.4f} [{ci_low:.4f}, {ci_high:.4f}] confirms null/low "
                    f"correspondence bound <= {band:.4f}."
                )
            elif has_gap_dev:
                verdict = "gap-explained"
                rationale = (
                    f"Observed {obs:.4f} exceeds null upper bound {band:.4f}; "
                    f"measured deviations explain the shift."
                )
            else:
                verdict = "not_replicated"
                rationale = f"Observed {obs:.4f} exceeds null bound {band:.4f} without explanation."
        else:
            ci_spans_zero = ci_low <= 0.0 <= ci_high
            within_null = abs(obs) <= band
            if within_null or ci_spans_zero:
                verdict = "replicated"
                rationale = (
                    f"Observed {obs:.4f} [{ci_low:.4f}, {ci_high:.4f}] is consistent with "
                    f"pre-registered null band [-{band:.4f}, +{band:.4f}]."
                )
            elif has_gap_dev:
                verdict = "gap-explained"
                rationale = (
                    f"Observed {obs:.4f} departs from null margin {band:.4f}; "
                    f"measured deviations quantify the divergence."
                )
            else:
                verdict = "not_replicated"
                rationale = f"Observed {obs:.4f} [{ci_low:.4f}, {ci_high:.4f}] rejects null margin {band:.4f}."

    return ClaimVerdict(
        claim_id=claim.claim_id,
        metric=claim.metric,
        observed=round(obs, 6),
        ci_low=round(ci_low, 6),
        ci_high=round(ci_high, 6),
        ci_method=ci_method,
        n=claim.n,
        tolerance_kind=rule.kind,
        reference_value=ref,
        tolerance_band=band,
        verdict=verdict,
        rationale=rationale,
    )


def aggregate_overall_verdict(verdicts: Sequence[ClaimVerdict]) -> VerdictKind:
    """Aggregate claim-level verdicts into a single reproduction-level verdict."""
    if not verdicts:
        raise ValueError("Cannot aggregate empty claim verdict list")
    if any(v.verdict == "not_replicated" for v in verdicts):
        return "not_replicated"
    if any(v.verdict == "gap-explained" for v in verdicts):
        return "gap-explained"
    return "replicated"
