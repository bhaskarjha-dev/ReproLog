"""ReproLog CLI providing protocol check, offline demo, host eval, TMLR report, and C8 evidence."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from reprolog.cost import load_spend_ledger, reconcile_manifest_cost
from reprolog.deviations import audit_deviations
from reprolog.evidence import build_evidence_report, resolve_utc_now
from reprolog.links import verify_manifest_links
from reprolog.manifest import PreRegistrationStatus, load_manifest, verify_pre_registration
from reprolog.report import (
    REPORT_FILENAMES,
    generate_svg_plots,
    render_aggregate_report,
    render_tmlr_report,
)
from reprolog.schemas import (
    C2CostSummary,
    C2ExtensionSummary,
    ClaimVerdict,
    ReproC2Results,
    ReproManifest,
    validate_against_schema,
)
from reprolog.verdict import aggregate_overall_verdict, evaluate_claim_verdict

app = typer.Typer(name="reprolog", no_args_is_help=True, add_completion=False)
console = Console()

_MANIFEST_IDS = ("holdout", "kramak_bench", "probescope")
_HOST_SUBDIRS = {
    "holdout": Path("../holdout"),
    "kramak_bench": Path("../kramak"),
    "probescope": Path("../probescope"),
}


def evaluate_manifest_bundle(
    manifest_paths: list[Path],
    *,
    protocol_path: Path,
    manifest_schema: Path,
    c2_schema: Path,
    spend_csv: Path,
    out_results_dir: Path,
    repo_root: Path = Path("."),
    check_host_siblings: bool = False,
) -> list[tuple[ReproManifest, ReproC2Results, PreRegistrationStatus, Path]]:
    """Validate manifests, compute statistical verdicts, and write Contract C2 results JSONs."""
    ledger = load_spend_ledger(spend_csv)
    evaluated: list[tuple[ReproManifest, ReproC2Results, PreRegistrationStatus, Path]] = []

    for m_path in manifest_paths:
        manifest = load_manifest(m_path, schema_path=manifest_schema)
        host_dir = _HOST_SUBDIRS.get(manifest.repro_id) if check_host_siblings else None
        if host_dir is not None and not host_dir.exists():
            host_dir = None

        pre_reg = verify_pre_registration(
            manifest,
            protocol_path=protocol_path,
            host_repo_dir=host_dir,
        )
        if not pre_reg.verified:
            raise RuntimeError(f"Pre-registration failed for {manifest.repro_id}: {pre_reg.reason}")

        dev_audit = audit_deviations(manifest)
        if not dev_audit.passed:
            raise RuntimeError(
                f"Deviation audit failed for {manifest.repro_id}: "
                f"undocumented={dev_audit.undocumented_parameters}"
            )

        cost_rec = reconcile_manifest_cost(manifest, ledger)
        if not cost_rec.matched:
            raise RuntimeError(
                f"Cost ledger mismatch for {manifest.repro_id}: drift={cost_rec.drift_inr} INR"
            )

        link_res = verify_manifest_links(manifest, repo_root=repo_root, host_repo_dir=host_dir)
        if not link_res.passed:
            raise RuntimeError(
                f"Link verification failed for {manifest.repro_id}: {link_res.errors}"
            )

        verdicts: list[ClaimVerdict] = [
            evaluate_claim_verdict(c, manifest.deviations) for c in manifest.claims
        ]
        overall = aggregate_overall_verdict(verdicts)

        c2_obj = ReproC2Results(
            suite=f"reprolog_{manifest.repro_id}",
            repro_id=manifest.repro_id,
            paper_arxiv=manifest.paper_arxiv,
            host_repo=manifest.host_repo,
            pinned_commit=manifest.pinned_commit,
            protocol_sha256=manifest.protocol_sha256,
            pre_registration_verified=pre_reg.verified,
            git_ancestry_verified=pre_reg.git_ancestry_verified,
            verification_level=manifest.verification_level,
            generated_at=__import__('datetime').datetime.now(__import__('datetime').UTC).isoformat().replace("+00:00", "Z"),
            overall_verdict=overall,
            claim_verdicts=verdicts,
            extension_result=C2ExtensionSummary(
                extension_id=manifest.extension.extension_id,
                title=manifest.extension.title,
                metric_name=manifest.extension.metric_name,
                observed=manifest.extension.observed,
                ci_low=manifest.extension.ci_low,
                ci_high=manifest.extension.ci_high,
                n=manifest.extension.n,
                passed=manifest.extension.passed,
                summary=manifest.extension.summary,
            ),
            deviations_measured_total_delta=dev_audit.total_measured_delta,
            undocumented_deviations_count=len(dev_audit.undocumented_parameters),
            cost=C2CostSummary(
                list_cost_usd=manifest.cost.list_cost_usd,
                list_cost_inr=manifest.cost.list_cost_inr,
                cash_paid_inr=manifest.cost.cash_paid_inr,
                wall_minutes=manifest.cost.wall_minutes,
                gpu_hours=manifest.cost.gpu_hours,
            ),
            derived_from=manifest.derived_from,
        )
        c2_dict = c2_obj.model_dump(mode="json")
        if c2_schema.exists():
            validate_against_schema(c2_dict, c2_schema)

        target_dir = out_results_dir / manifest.repro_id
        target_dir.mkdir(parents=True, exist_ok=True)
        res_path = target_dir / "results.json"
        res_path.write_text(json.dumps(c2_dict, indent=2) + "\n", encoding="utf-8")
        evaluated.append((manifest, c2_obj, pre_reg, res_path))

    return evaluated


def _resolve_manifest_paths(manifests_dir: Path, fixtures_dir: Path) -> list[Path]:
    paths: list[Path] = []
    for rid in _MANIFEST_IDS:
        live = manifests_dir / f"{rid}.yaml"
        fix = fixtures_dir / f"{rid}.yaml"
        if live.exists():
            paths.append(live)
        elif fix.exists():
            paths.append(fix)
        else:
            raise FileNotFoundError(
                f"Missing manifest for '{rid}' in {manifests_dir} or {fixtures_dir}"
            )
    return paths


@app.command()
def demo(
    out_dir: Path = typer.Option(Path(".reprolog_cache/demo"), help="Demo output directory"),
) -> None:
    """Run offline deterministic 3-paper synthetic demo under PROTOCOL.md."""
    fix_manifests = [Path("tests/fixtures/manifests") / f"{rid}.yaml" for rid in _MANIFEST_IDS]
    evaluated = evaluate_manifest_bundle(
        fix_manifests,
        protocol_path=Path("PROTOCOL.md"),
        manifest_schema=Path("contracts/repro_manifest.schema.json"),
        c2_schema=Path("contracts/c2_results.schema.json"),
        spend_csv=Path("tests/fixtures/spend.csv"),
        out_results_dir=out_dir / "results",
        check_host_siblings=False,
    )
    pairs = [(m, r) for m, r, _, _ in evaluated]
    reports_dir = out_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    generate_svg_plots(pairs, reports_dir / "assets")
    for m, r, st, _ in evaluated:
        rep_txt = render_tmlr_report(m, r, st)
        (reports_dir / REPORT_FILENAMES[m.repro_id]).write_text(rep_txt, encoding="utf-8")
        console.print(
            f"[green]{m.repro_id}[/green]: {r.overall_verdict} "
            f"(claims={len(r.claim_verdicts)}, ext_passed={r.extension_result.passed})"
        )
    console.print(f"[bold]Offline 3-paper demo completed -> {out_dir}[/bold]")


@app.command("eval")
def eval_cmd(
    manifests_dir: Path = typer.Option(Path("manifests"), help="Manifests directory"),
    fixtures_dir: Path = typer.Option(
        Path("tests/fixtures/manifests"), help="Fallback fixtures dir"
    ),
    spend_csv: Path = typer.Option(Path("spend.csv"), help="Spend CSV path"),
    results_dir: Path = typer.Option(Path("results"), help="Output results directory"),
    check_siblings: bool = typer.Option(False, help="Also verify sibling git repos when present"),
) -> None:
    """Verify manifests, deviation logs, cost ledger, and pinned commits into results/."""
    m_paths = _resolve_manifest_paths(manifests_dir, fixtures_dir)
    active_spend = spend_csv if spend_csv.exists() else Path("tests/fixtures/spend.csv")
    evaluated = evaluate_manifest_bundle(
        m_paths,
        protocol_path=Path("PROTOCOL.md"),
        manifest_schema=Path("contracts/repro_manifest.schema.json"),
        c2_schema=Path("contracts/c2_results.schema.json"),
        spend_csv=active_spend,
        out_results_dir=results_dir,
        check_host_siblings=check_siblings,
    )
    for m, r, st, res_path in evaluated:
        console.print(
            f"[green]{m.repro_id}[/green] ({m.verification_level}): {r.overall_verdict} | "
            f"pre_reg={st.mode} | dev_delta={r.deviations_measured_total_delta:.4f} -> {res_path}"
        )


@app.command()
def report(
    manifests_dir: Path = typer.Option(Path("manifests"), help="Manifests directory"),
    fixtures_dir: Path = typer.Option(
        Path("tests/fixtures/manifests"), help="Fallback fixtures dir"
    ),
    spend_csv: Path = typer.Option(Path("spend.csv"), help="Spend CSV path"),
    results_dir: Path = typer.Option(Path("results"), help="Output results directory"),
    reports_dir: Path = typer.Option(Path("reports"), help="Output TMLR reports directory"),
    summary_md: Path = typer.Option(Path("docs/report.md"), help="Summary report Markdown"),
) -> None:
    """Render all three TMLR reproducibility reports, SVG plots, and docs/report.md."""
    m_paths = _resolve_manifest_paths(manifests_dir, fixtures_dir)
    active_spend = spend_csv if spend_csv.exists() else Path("tests/fixtures/spend.csv")
    evaluated = evaluate_manifest_bundle(
        m_paths,
        protocol_path=Path("PROTOCOL.md"),
        manifest_schema=Path("contracts/repro_manifest.schema.json"),
        c2_schema=Path("contracts/c2_results.schema.json"),
        spend_csv=active_spend,
        out_results_dir=results_dir,
        check_host_siblings=False,
    )
    reports_dir.mkdir(parents=True, exist_ok=True)
    pairs = [(m, r) for m, r, _, _ in evaluated]
    generate_svg_plots(pairs, reports_dir / "assets")
    for m, r, st, _ in evaluated:
        out_md = reports_dir / REPORT_FILENAMES[m.repro_id]
        out_md.write_text(render_tmlr_report(m, r, st), encoding="utf-8")
        console.print(f"Rendered {out_md}")
    summary_md.parent.mkdir(parents=True, exist_ok=True)
    summary_md.write_text(render_aggregate_report(pairs), encoding="utf-8")
    console.print(f"Rendered {summary_md}")


@app.command()
def evidence(
    manifests_dir: Path = typer.Option(Path("manifests"), help="Manifests directory"),
    fixtures_dir: Path = typer.Option(
        Path("tests/fixtures/manifests"), help="Fallback fixtures dir"
    ),
    spend_csv: Path = typer.Option(Path("spend.csv"), help="Spend CSV path"),
    results_dir: Path = typer.Option(Path("results"), help="Results directory"),
) -> None:
    """Compile Contract C8 evidence.json and update README.md evidence table."""
    m_paths = _resolve_manifest_paths(manifests_dir, fixtures_dir)
    active_spend = spend_csv if spend_csv.exists() else Path("tests/fixtures/spend.csv")
    evaluated = evaluate_manifest_bundle(
        m_paths,
        protocol_path=Path("PROTOCOL.md"),
        manifest_schema=Path("contracts/repro_manifest.schema.json"),
        c2_schema=Path("contracts/c2_results.schema.json"),
        spend_csv=active_spend,
        out_results_dir=results_dir,
        check_host_siblings=False,
    )
    rep = build_evidence_report(evaluated)
    console.print(f"[green]Updated evidence.json and README.md ({len(rep.rows)} rows).[/green]")
