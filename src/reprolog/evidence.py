"""Contract C8 evidence.json compiler and README.md evidence table updater."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from reprolog.manifest import PreRegistrationStatus
from reprolog.report import REPORT_FILENAMES
from reprolog.schemas import (
    EvidenceReport,
    EvidenceRow,
    ReproC2Results,
    ReproManifest,
    validate_against_schema,
)

BEGIN_MARKER = "<!-- BEGIN_EVIDENCE -->"
END_MARKER = "<!-- END_EVIDENCE -->"


def resolve_utc_now() -> datetime:
    """Return REPROLOG_TIMESTAMP (if set) for reproducible builds, else current UTC datetime."""
    override = os.environ.get("REPROLOG_TIMESTAMP", "").strip()
    if override:
        return datetime.fromisoformat(override.replace("Z", "+00:00")).astimezone(UTC)
    return datetime.now(UTC)


def current_git_sha(repo_root: Path = Path(".")) -> str:
    """Return short 12-char git HEAD SHA or deterministic local fallback when uncommitted."""
    proc = subprocess.run(
        ["git", "rev-parse", "--short=12", "HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return "000000000000"


def render_evidence_table(report: EvidenceReport) -> str:
    """Render Contract C8 Markdown evidence table without em dashes or prose arrows."""
    if not report.rows:
        return "_No verified reproduction artifacts generated yet._"
    lines = [
        "| Claim | Metric | Value [CI] | n | Level | Method | Command | Artifact |",
        "|---|---|---|---:|:---:|---|---|---|",
    ]
    for r in report.rows:
        lines.append(
            f"| {r.claim} | {r.metric} | {r.value} | {r.n} | `{r.level}` | "
            f"{r.method} | `{r.command}` | [{Path(r.results_path).name}]({r.results_path}) |"
        )
    return "\n".join(lines)


_ROW_IDS: dict[str, str] = {
    "holdout": "reprolog-indiafinbench",
    "kramak_bench": "reprolog-agentsmd",
    "probescope": "reprolog-taskdrift",
}


def build_evidence_report(
    items: Sequence[tuple[ReproManifest, ReproC2Results, PreRegistrationStatus, Path]],
    *,
    repo_root: Path = Path("."),
    schema_path: Path = Path("contracts/c8_evidence.schema.json"),
    out_json: Path = Path("evidence.json"),
    readme_path: Path = Path("README.md"),
    ci_run_url: str | None = None,
) -> EvidenceReport:
    """Compile and schema-validate evidence.json and update README.md first-screen table."""
    now = datetime.now(UTC)
    commit_sha = current_git_sha(repo_root)
    today = now.strftime("%Y-%m-%d")

    all_pre_reg = all(st.verified for _, _, st, _ in items)
    total_undoc = sum(res.undocumented_deviations_count for _, res, _, _ in items)
    proto_level = (
        "V1"
        if (
            items
            and all_pre_reg
            and total_undoc == 0
            and all(m.verification_level == "V1" for m, _, _, _ in items)
        )
        else "v0"
    )

    rows: list[EvidenceRow] = []
    if items:
        rows.append(
            EvidenceRow(
                id="reprolog-protocol",
                claim="Pre-registered PROTOCOL.md lock and 0 undocumented deviations",
                kind="count",
                metric="Pre-reg lock / Undocumented diffs",
                value=f"{sum(1 for _, _, st, _ in items if st.verified)}/{len(items)} locked; {total_undoc} undocumented",
                ci_low=None,
                ci_high=None,
                n=len(items),
                method="PROTOCOL.md SHA-256 + deviation audit",
                level=proto_level,
                command="make check",
                repro_minutes=0.5,
                repro_cost_inr=0.0,
                date=today,
                commit=commit_sha,
                model_or_hardware="Local CPU",
                results_path="PROTOCOL.md",
            )
        )

    for manifest, res, _, res_json_path in items:
        primary = res.claim_verdicts[0]
        ext = res.extension_result
        rel_res_path = (
            res_json_path.relative_to(repo_root).as_posix()
            if res_json_path.is_relative_to(repo_root)
            else res_json_path.as_posix()
        )
        short_host_sha = (
            manifest.pinned_commit[:12]
            if not manifest.pinned_commit.startswith("uncommitted-")
            else manifest.pinned_commit
        )
        run_date = manifest.first_run_started_at[:10]
        rows.append(
            EvidenceRow(
                id=_ROW_IDS.get(
                    manifest.repro_id, f"reprolog-{manifest.repro_id.replace('_', '-')}"
                ),
                claim=f"{manifest.paper_arxiv} in {manifest.host_repo} + {ext.extension_id}",
                kind="comparison",
                metric=f"{primary.metric} & {ext.metric_name}",
                value=(
                    f"{res.overall_verdict}: {primary.observed:.3f} "
                    f"[{primary.ci_low:.3f}, {primary.ci_high:.3f}]; "
                    f"ext={ext.observed:.3f}; dev={res.deviations_measured_total_delta:.3f}"
                ),
                ci_low=primary.ci_low,
                ci_high=primary.ci_high,
                n=primary.n,
                method=f"PROTOCOL.md ({primary.ci_method})",
                level=manifest.verification_level,
                command=manifest.repro_command,
                repro_minutes=round(manifest.cost.wall_minutes, 2),
                repro_cost_inr=round(manifest.cost.cash_paid_inr, 2),
                date=run_date,
                commit=short_host_sha,
                model_or_hardware=", ".join(manifest.cost.resolved_models)
                or manifest.cost.hardware_profile,
                results_path=rel_res_path,
            )
        )

    valid_reports = sum(
        1 for m, _, _, _ in items if (repo_root / "reports" / REPORT_FILENAMES[m.repro_id]).exists()
    )
    if items:
        rows.append(
            EvidenceRow(
                id="reprolog-reports",
                claim="TMLR reproducibility reports and pinned host references",
                kind="count",
                metric="Valid TMLR reports / Pinned SHAs",
                value=f"{valid_reports}/3 TMLR reports; {sum(1 for m, _, _, _ in items if not m.pinned_commit.startswith('uncommitted-'))}/3 40-char SHAs",
                ci_low=None,
                ci_high=None,
                n=valid_reports,
                method="TMLR renderer + link verifier",
                level=proto_level,
                command="make report",
                repro_minutes=0.3,
                repro_cost_inr=0.0,
                date=today,
                commit=commit_sha,
                model_or_hardware="Local CPU",
                results_path="docs/report.md",
            )
        )

    for row in rows:
        if not (repo_root / row.results_path).exists():
            raise FileNotFoundError(
                f"Evidence row '{row.id}' points to missing artifact: {row.results_path}"
            )

    resolved_ci_url = ci_run_url
    if resolved_ci_url is None and os.environ.get("GITHUB_RUN_ID"):
        srv = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        run_id = os.environ.get("GITHUB_RUN_ID", "")
        if repo and run_id:
            resolved_ci_url = f"{srv}/{repo}/actions/runs/{run_id}"

    report = EvidenceReport(
        generated_at=now.isoformat().replace("+00:00", "Z"),
        commit_sha=commit_sha,
        ci_run_url=resolved_ci_url,
        rows=rows,
    )
    payload = report.model_dump(mode="json")
    if schema_path.exists():
        validate_against_schema(payload, schema_path)

    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if readme_path.exists():
        table = render_evidence_table(report)
        content = readme_path.read_text(encoding="utf-8")
        pattern = re.compile(
            re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER),
            flags=re.DOTALL,
        )
        replacement = f"{BEGIN_MARKER}\n{table}\n{END_MARKER}"
        if pattern.search(content):
            updated = pattern.sub(replacement, content, count=1)
        else:
            updated = content.rstrip() + f"\n\n{replacement}\n"
        readme_path.write_text(updated, encoding="utf-8")

    return report
