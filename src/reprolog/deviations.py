"""Deviation completeness verification and quantitative impact aggregation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from reprolog.schemas import DeviationEntry, ReproManifest


@dataclass(frozen=True)
class DeviationAudit:
    """Audit summary proving zero undocumented differences and total measured delta."""

    passed: bool
    undocumented_parameters: tuple[str, ...]
    missing_ci_deviations: tuple[str, ...]
    total_measured_delta: float
    entry_count: int


def audit_deviations(
    manifest: ReproManifest,
    *,
    paper_baseline_config: Mapping[str, str] | None = None,
    host_runtime_config: Mapping[str, str] | None = None,
) -> DeviationAudit:
    """Verify every required/differing parameter is documented with measured impact and CI."""
    logged_params = {d.parameter for d in manifest.deviations}

    undocumented: list[str] = []
    # Check explicit config diff between paper baseline and host runtime when provided
    if paper_baseline_config is not None and host_runtime_config is not None:
        all_keys = sorted(set(paper_baseline_config.keys()) | set(host_runtime_config.keys()))
        for key in all_keys:
            p_val = paper_baseline_config.get(key)
            h_val = host_runtime_config.get(key)
            if p_val != h_val and key not in logged_params:
                undocumented.append(key)

    # Also enforce every declared required dimension has an explicit entry when setup deviates
    for req in manifest.required_dimensions:
        if req not in logged_params and req not in undocumented:
            undocumented.append(req)

    missing_ci: list[str] = []
    total_delta = 0.0
    for d in manifest.deviations:
        if d.ci_low > d.ci_high:
            missing_ci.append(d.deviation_id)
        total_delta += abs(d.measured_delta)

    passed = len(undocumented) == 0 and len(missing_ci) == 0
    return DeviationAudit(
        passed=passed,
        undocumented_parameters=tuple(sorted(undocumented)),
        missing_ci_deviations=tuple(sorted(missing_ci)),
        total_measured_delta=round(total_delta, 6),
        entry_count=len(manifest.deviations),
    )


def summarize_deviation_deltas(deviations: Sequence[DeviationEntry]) -> float:
    """Return signed sum of measured deviation impacts across logged deviations."""
    return round(sum(d.measured_delta for d in deviations), 6)
