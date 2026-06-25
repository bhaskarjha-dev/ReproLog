"""Additional tests for CLI commands, host adapters, deviation edge cases, and manifest validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from reprolog.adapters.holdout import load_holdout_summary
from reprolog.adapters.kramak_bench import load_kramak_bench_summary
from reprolog.adapters.probescope import load_probescope_summary
from reprolog.cli import app
from reprolog.cost import load_spend_ledger, write_spend_ledger
from reprolog.manifest import claims_and_tolerance_digest, load_manifest
from reprolog.schemas import SpendLedgerEntry


def test_cli_demo_command_succeeds(tmp_path: Path) -> None:
    runner = CliRunner()
    out_dir = tmp_path / "demo_out"
    res = runner.invoke(app, ["demo", "--out-dir", str(out_dir)])
    assert res.exit_code == 0, res.output
    for rid in ("holdout", "kramak_bench", "probescope"):
        assert (out_dir / "results" / rid / "results.json").exists()
    assert (out_dir / "reports" / "holdout.md").exists()
    assert (out_dir / "reports" / "kramak-bench.md").exists()
    assert (out_dir / "reports" / "probescope.md").exists()
    assert (out_dir / "reports" / "assets" / "verdict_forest.svg").exists()


def test_cli_eval_report_and_evidence_with_fixtures(tmp_path: Path) -> None:
    runner = CliRunner()
    res_dir = tmp_path / "results"
    rep_dir = tmp_path / "reports"
    sum_md = tmp_path / "docs" / "report.md"

    eval_res = runner.invoke(
        app,
        [
            "eval",
            "--manifests-dir",
            str(tmp_path / "missing_manifests"),
            "--fixtures-dir",
            "tests/fixtures/manifests",
            "--spend-csv",
            "tests/fixtures/spend.csv",
            "--results-dir",
            str(res_dir),
        ],
    )
    assert eval_res.exit_code == 0, eval_res.output

    rep_res = runner.invoke(
        app,
        [
            "report",
            "--manifests-dir",
            str(tmp_path / "missing_manifests"),
            "--fixtures-dir",
            "tests/fixtures/manifests",
            "--spend-csv",
            "tests/fixtures/spend.csv",
            "--results-dir",
            str(res_dir),
            "--reports-dir",
            str(rep_dir),
            "--summary-md",
            str(sum_md),
        ],
    )
    assert rep_res.exit_code == 0, rep_res.output
    assert sum_md.exists()
    assert (rep_dir / "holdout.md").exists()


def test_spend_ledger_roundtrip(tmp_path: Path) -> None:
    csv_path = tmp_path / "spend.csv"
    rows = [
        SpendLedgerEntry(
            date="2026-02-01",
            repro_id="holdout",
            model_id="gemma4:e4b",
            input_tokens=1000,
            cached_tokens=0,
            output_tokens=200,
            gpu_hours=0.1,
            wall_minutes=6.0,
            list_cost_usd=0.0,
            list_cost_inr=0.0,
            cash_paid_inr=0.0,
            notes="local ollama",
        )
    ]
    write_spend_ledger(rows, csv_path)
    loaded = load_spend_ledger(csv_path)
    assert loaded == rows


def test_adapters_handle_missing_or_empty_dirs(tmp_path: Path) -> None:
    assert load_holdout_summary(tmp_path / "missing") is None
    assert load_kramak_bench_summary(tmp_path / "missing") is None
    assert load_probescope_summary(tmp_path / "missing") is None

    fake_kramak = tmp_path / "kramak"
    bench_res = fake_kramak / "bench" / "results" / "fixture_demo"
    bench_res.mkdir(parents=True)
    (bench_res / "results.json").write_text(
        json.dumps(
            {
                "pilot_budget": {"list_cost_inr": 4.47},
                "comparisons": [
                    {
                        "contrast": "kramak_vs_plain",
                        "agent": "claude_code",
                        "metric": "pass_hat_1",
                        "value": 0.33,
                    }
                ],
                "reproduction_2602_11988": {"claims": [], "deviations": []},
            }
        ),
        encoding="utf-8",
    )
    ks = load_kramak_bench_summary(fake_kramak)
    assert ks is not None
    assert ks.kramak_vs_plain_pass_delta == pytest.approx(0.33)

    fake_probe = tmp_path / "probescope"
    (fake_probe / "results" / "reprolog_taskdrift").mkdir(parents=True)
    (fake_probe / "results" / "probes").mkdir(parents=True)
    (fake_probe / "results" / "reprolog_taskdrift" / "results.json").write_text(
        json.dumps(
            {
                "suite": "reprolog_taskdrift_offline",
                "metrics": [{"name": "ood_roc_auc", "value": 1.0}],
            }
        ),
        encoding="utf-8",
    )
    (fake_probe / "results" / "probes" / "results.json").write_text(
        json.dumps({"controls": {"split_by_template": {"out_template_auroc": 0.996}}}),
        encoding="utf-8",
    )
    ps = load_probescope_summary(fake_probe)
    assert ps is not None
    assert ps.results_json_path.name == "results.json"
    assert ps.probes_payload is not None
    assert ps.probes_payload["controls"]["split_by_template"][
        "out_template_auroc"
    ] == pytest.approx(0.996)

    fake_holdout = tmp_path / "holdout"
    ho_dir = fake_holdout / "results" / "indiafinbench" / "2026-07-28-reprolog"
    ho_dir.mkdir(parents=True)
    (ho_dir / "repro_indiafinbench_summary.json").write_text(
        json.dumps({"repro_id": "holdout", "claims": {"IFB-C2": {"observed": 15.0}}}),
        encoding="utf-8",
    )
    hs = load_holdout_summary(fake_holdout)
    assert hs is not None
    assert hs.payload["claims"]["IFB-C2"]["observed"] == pytest.approx(15.0)


def test_claims_digest_changes_when_tolerance_changes() -> None:
    m = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    d1 = claims_and_tolerance_digest(m)
    modified_claim = m.claims[0].model_copy(
        update={
            "tolerance": m.claims[0].tolerance.model_copy(
                update={"tolerance_band": m.claims[0].tolerance.tolerance_band + 0.1}
            )
        }
    )
    m2 = m.model_copy(update={"claims": [modified_claim, *m.claims[1:]]})
    d2 = claims_and_tolerance_digest(m2)
    assert d1 != d2
