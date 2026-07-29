"""End-to-end tests for offline demo, TMLR report determinism, SVG output, and C8 evidence."""

from __future__ import annotations

import json
from pathlib import Path

from reprolog.cli import evaluate_manifest_bundle
from reprolog.evidence import build_evidence_report
from reprolog.report import (
    REPORT_FILENAMES,
    generate_svg_plots,
    render_aggregate_report,
    render_tmlr_report,
)


def test_e2e_offline_three_paper_bundle_tmlr_and_c8(tmp_path: Path) -> None:
    manifest_paths = [
        Path("tests/fixtures/manifests/holdout.yaml"),
        Path("tests/fixtures/manifests/kramak_bench.yaml"),
        Path("tests/fixtures/manifests/probescope.yaml"),
    ]
    evaluated = evaluate_manifest_bundle(
        manifest_paths,
        protocol_path=Path("PROTOCOL.md"),
        manifest_schema=Path("contracts/repro_manifest.schema.json"),
        c2_schema=Path("contracts/c2_results.schema.json"),
        spend_csv=Path("tests/fixtures/spend.csv"),
        out_results_dir=tmp_path / "results",
        repo_root=Path("."),
    )
    assert len(evaluated) == 3

    reports_dir = tmp_path / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    pairs = [(m, r) for m, r, _, _ in evaluated]
    svgs = generate_svg_plots(pairs, reports_dir / "assets")
    assert len(svgs) == 2
    for svg in svgs:
        assert svg.exists()
        assert svg.stat().st_size > 1000
        assert svg.stat().st_size < 200 * 1024

    for m, r, st, res_path in evaluated:
        assert res_path.exists()
        md1 = render_tmlr_report(m, r, st)
        md2 = render_tmlr_report(m, r, st)
        assert md1 == md2
        assert "TMLR Reproducibility Certification Report" in md1
        assert "## 5. Methodology Deviations and Measured Effects" in md1
        assert "## 7. Failing-Capable Extension Result" in md1
        assert "\u2014" not in md1
        assert " -> " not in md1
        (reports_dir / REPORT_FILENAMES[m.repro_id]).write_text(md1, encoding="utf-8")

    summary_txt = render_aggregate_report(pairs)
    assert "Explicit Non-Claims" in summary_txt
    assert "\u2014" not in summary_txt

    # Ensure C8 report generation validates and never injects un-submitted journal claims
    readme_copy = tmp_path / "README.md"
    readme_copy.write_text(
        "# ReproLog\n\n<!-- BEGIN_EVIDENCE -->\n<!-- END_EVIDENCE -->\n", encoding="utf-8"
    )
    ev_out = tmp_path / "evidence.json"

    # Build a repo_root mirror of required result_paths under tmp_path
    (tmp_path / "PROTOCOL.md").write_text(
        Path("PROTOCOL.md").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "report.md").write_text(summary_txt, encoding="utf-8")

    # Point evaluated result paths to tmp_path/results/... cleanly
    ev_report = build_evidence_report(
        evaluated,
        repo_root=tmp_path,
        schema_path=Path("contracts/c8_evidence.schema.json"),
        out_json=ev_out,
        readme_path=readme_copy,
    )
    assert len(ev_report.rows) == 5
    ev_text = ev_out.read_text(encoding="utf-8")
    assert "accepted" not in ev_text.lower()
    assert "submitted" not in ev_text.lower()
    parsed = json.loads(ev_text)
    assert parsed["project"] == "reprolog"
    assert "reprolog-indiafinbench" in ev_text
    assert "reprolog-agentsmd" in ev_text
    assert "reprolog-taskdrift" in ev_text
    readme_after = readme_copy.read_text(encoding="utf-8")
    assert "reprolog" in readme_after.lower()
    assert "arXiv:2604.19298" in readme_after
    assert "arXiv:2602.11988" in readme_after
    assert "arXiv:2406.00799" in readme_after
