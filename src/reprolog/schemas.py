"""Strict Pydantic v2 data models and JSON Schema helpers for ReproLog."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ConfigDict, Field, field_validator

ReproId = Literal["holdout", "kramak_bench", "probescope"]
VerdictKind = Literal["replicated", "gap-explained", "not_replicated"]
ToleranceKind = Literal["value", "threshold", "null"]
MetricKind = Literal["rate", "f1", "delta", "rho", "auc"]
DirectionKind = Literal["higher", "lower", "null_or_non_sig", "within_band"]
BoundOperator = Literal["ge", "le", "abs_le", "symmetric"]
VerificationLevel = Literal["V1", "v0"]

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_PINNED_SHA_RE = re.compile(r"^([0-9a-f]{40}|uncommitted-local-[a-z0-9\-]+)$")
_ARXIV_RE = re.compile(r"^arXiv:\d{4}\.\d{4,5}$")


class StrictModel(BaseModel):
    """Base Pydantic model disallowing unknown keys."""

    model_config = ConfigDict(extra="forbid")


class ToleranceRule(StrictModel):
    """Pre-registered tolerance rule without post-hoc TOST adjustments."""

    kind: ToleranceKind
    reference_value: float
    tolerance_band: float = Field(ge=0.0)
    bound_operator: BoundOperator = "symmetric"


class ClaimSpec(StrictModel):
    """Pre-registered empirical claim and observed interval metrics."""

    claim_id: str = Field(min_length=2)
    summary: str = Field(min_length=5)
    metric: str = Field(min_length=1)
    metric_kind: MetricKind
    expected_direction: DirectionKind
    tolerance: ToleranceRule
    observed: float
    ci_low: float
    ci_high: float
    ci_method: str = Field(min_length=1)
    n: int = Field(ge=1)
    seed: int = Field(ge=0)
    samples_a: list[float] | None = None
    samples_b: list[float] | None = None
    successes: int | None = Field(default=None, ge=0)


class ReimplNote(StrictModel):
    """Mapping from paper algorithm/component to host repository re-implementation."""

    module_path: str = Field(min_length=1)
    paper_component: str = Field(min_length=1)
    notes: str = Field(min_length=1)


class DeviationEntry(StrictModel):
    """Logged deviation between paper setup and host setup with measured impact."""

    deviation_id: str = Field(min_length=1)
    parameter: str = Field(min_length=1)
    paper_val: str = Field(min_length=1)
    repro_val: str = Field(min_length=1)
    measured_delta: float
    ci_low: float
    ci_high: float
    explains_claim_ids: list[str] = Field(default_factory=list)
    rationale: str = Field(min_length=1)


class ExtensionResult(StrictModel):
    """Failing-capable extension result reported without suppressing negative outcomes."""

    extension_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    falsification_criterion: str = Field(min_length=1)
    metric_name: str = Field(min_length=1)
    observed: float
    ci_low: float
    ci_high: float
    n: int = Field(ge=1)
    passed: bool
    summary: str = Field(min_length=1)


class CostSummary(StrictModel):
    """Public list-price and actual cash spend ledger for a reproduction."""

    price_table_date: str = Field(min_length=4)
    list_cost_usd: float = Field(ge=0.0)
    list_cost_inr: float = Field(ge=0.0)
    cash_paid_inr: float = Field(ge=0.0)
    wall_minutes: float = Field(ge=0.0)
    gpu_hours: float = Field(ge=0.0)
    hardware_profile: str = Field(min_length=1)
    resolved_models: list[str] = Field(default_factory=list)


class DerivedSource(StrictModel):
    """SHA-256 lineage pointer to an upstream host result or fixture artifact."""

    path: str = Field(min_length=1)
    sha256: str

    @field_validator("sha256")
    @classmethod
    def _validate_hex64(cls, value: str) -> str:
        if not _HEX64_RE.match(value):
            raise ValueError(f"Expected 64-char lowercase hex sha256, got {value!r}")
        return value


class ReproManifest(StrictModel):
    """Pre-registered reproduction manifest conforming to PROTOCOL.md."""

    schema_version: Literal["1.0.0"] = "1.0.0"
    repro_id: ReproId
    paper_arxiv: str
    paper_title: str = Field(min_length=5)
    host_repo: str = Field(min_length=1)
    host_repo_url: str = Field(min_length=10)
    pinned_commit: str
    pre_reg_commit_sha: str
    pre_registered_at: str
    first_run_started_at: str
    protocol_version: Literal["1.0.0"] = "1.0.0"
    protocol_sha256: str
    repro_command: str = Field(min_length=3)
    verification_level: VerificationLevel
    required_dimensions: list[str] = Field(min_length=1)
    claims: list[ClaimSpec] = Field(min_length=1)
    reimplementation_notes: list[ReimplNote] = Field(min_length=1)
    deviations: list[DeviationEntry] = Field(default_factory=list)
    extension: ExtensionResult
    cost: CostSummary
    derived_from: list[DerivedSource] = Field(default_factory=list)

    @field_validator("paper_arxiv")
    @classmethod
    def _validate_arxiv(cls, value: str) -> str:
        if not _ARXIV_RE.match(value):
            raise ValueError(f"Expected arXiv:YYMM.NNNNN identifier, got {value!r}")
        return value

    @field_validator("pinned_commit", "pre_reg_commit_sha")
    @classmethod
    def _validate_commit_ref(cls, value: str) -> str:
        if not _PINNED_SHA_RE.match(value):
            raise ValueError(
                f"Commit reference must be 40-char hex SHA or uncommitted-local-<tag>, got {value!r}"
            )
        return value

    @field_validator("protocol_sha256")
    @classmethod
    def _validate_protocol_sha(cls, value: str) -> str:
        if not _HEX64_RE.match(value):
            raise ValueError(f"Expected 64-char hex protocol_sha256, got {value!r}")
        return value


class ClaimVerdict(StrictModel):
    """Deterministic statistical verdict for a single pre-registered claim."""

    claim_id: str = Field(min_length=1)
    metric: str = Field(min_length=1)
    observed: float
    ci_low: float
    ci_high: float
    ci_method: str = Field(min_length=1)
    n: int = Field(ge=1)
    tolerance_kind: ToleranceKind
    reference_value: float
    tolerance_band: float = Field(ge=0.0)
    verdict: VerdictKind
    rationale: str = Field(min_length=1)


class C2ExtensionSummary(StrictModel):
    """Normalized extension outcome embedded in C2 results."""

    extension_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    metric_name: str = Field(min_length=1)
    observed: float
    ci_low: float
    ci_high: float
    n: int = Field(ge=1)
    passed: bool
    summary: str = Field(min_length=1)


class C2CostSummary(StrictModel):
    """Normalized cost summary embedded in C2 results."""

    list_cost_usd: float = Field(ge=0.0)
    list_cost_inr: float = Field(ge=0.0)
    cash_paid_inr: float = Field(ge=0.0)
    wall_minutes: float = Field(ge=0.0)
    gpu_hours: float = Field(ge=0.0)


class ReproC2Results(StrictModel):
    """Contract C2 aggregate evaluation results document for one reproduction."""

    schema_version: Literal["1.0.0"] = "1.0.0"
    suite: str = Field(min_length=1)
    repro_id: str = Field(min_length=1)
    paper_arxiv: str
    host_repo: str = Field(min_length=1)
    pinned_commit: str = Field(min_length=7)
    protocol_sha256: str
    pre_registration_verified: bool
    git_ancestry_verified: bool = False
    verification_level: VerificationLevel
    generated_at: str
    overall_verdict: VerdictKind
    claim_verdicts: list[ClaimVerdict] = Field(min_length=1)
    extension_result: C2ExtensionSummary
    deviations_measured_total_delta: float
    undocumented_deviations_count: int = Field(default=0, ge=0)
    cost: C2CostSummary
    derived_from: list[DerivedSource] = Field(default_factory=list)


class PriceEntry(StrictModel):
    """Public list pricing for one model or local runtime."""

    provider: str = Field(min_length=1)
    input_per_1m_usd: float = Field(ge=0.0)
    cached_per_1m_usd: float = Field(ge=0.0)
    output_per_1m_usd: float = Field(ge=0.0)
    gpu_hour_usd: float = Field(default=0.0, ge=0.0)
    notes: str = ""


class PricesTable(StrictModel):
    """Dated public list-price table aligned with Contract C5."""

    as_of_date: str
    usd_to_inr: float = Field(gt=0.0)
    source_urls: list[str] = Field(default_factory=list)
    models: dict[str, PriceEntry]

    def compute_cost(
        self,
        model_id: str,
        *,
        input_tokens: int = 0,
        cached_tokens: int = 0,
        output_tokens: int = 0,
        gpu_hours: float = 0.0,
    ) -> tuple[float, float]:
        """Return (usd, inr) list cost for tokens and GPU-hours."""
        entry = self.models.get(model_id)
        if entry is None:
            return 0.0, 0.0
        non_cached = max(0, input_tokens - cached_tokens)
        usd = (
            (non_cached / 1_000_000.0) * entry.input_per_1m_usd
            + (cached_tokens / 1_000_000.0) * entry.cached_per_1m_usd
            + (output_tokens / 1_000_000.0) * entry.output_per_1m_usd
            + max(0.0, gpu_hours) * entry.gpu_hour_usd
        )
        inr = usd * self.usd_to_inr
        return round(usd, 8), round(inr, 6)


class SpendLedgerEntry(StrictModel):
    """Single row in spend.csv."""

    date: str = Field(min_length=4)
    repro_id: ReproId
    model_id: str = Field(min_length=1)
    input_tokens: int = Field(ge=0)
    cached_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    gpu_hours: float = Field(ge=0.0)
    wall_minutes: float = Field(ge=0.0)
    list_cost_usd: float = Field(ge=0.0)
    list_cost_inr: float = Field(ge=0.0)
    cash_paid_inr: float = Field(ge=0.0)
    notes: str = ""


EvidenceKind = Literal["comparison", "calibration", "power", "count", "latency", "cost", "other"]
EvidenceLevel = Literal["V1", "V2", "V3", "v0"]


class EvidenceRow(StrictModel):
    """Single row in Contract C8 evidence.json."""

    id: str
    claim: str = Field(min_length=1)
    kind: EvidenceKind
    metric: str = Field(min_length=1)
    value: str = Field(min_length=1)
    ci_low: float | None = None
    ci_high: float | None = None
    n: int = Field(ge=0)
    method: str = Field(min_length=1)
    level: EvidenceLevel
    command: str = Field(min_length=1)
    repro_minutes: float = Field(ge=0.0)
    repro_cost_inr: float = Field(ge=0.0)
    date: str = Field(min_length=1)
    commit: str = Field(min_length=1)
    model_or_hardware: str = Field(min_length=1)
    results_path: str = Field(min_length=1)


class EvidenceReport(StrictModel):
    """Root envelope for Contract C8 evidence.json."""

    schema_version: str = "1.0.0"
    project: str = "reprolog"
    repository: str = "https://github.com/bhaskarjha-dev/reprolog"
    generated_at: str
    commit_sha: str = Field(min_length=1)
    ci_run_url: str | None = None
    rows: list[EvidenceRow] = Field(default_factory=list)


def validate_against_schema(instance: dict[str, Any], schema_path: Path) -> None:
    """Validate a JSON-serializable payload strictly against a Draft 2020-12 JSON Schema."""
    schema_obj = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema_obj, format_checker=FormatChecker())
    validator.validate(instance)
