"""Read adapter for Kramak Bench (arXiv:2602.11988 AGENTS.md reproduction)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class KramakBenchReproSummary:
    """Normalized summary extracted from a local kramak/bench checkout."""

    host_commit_sha: str
    bench_uncommitted: bool
    results_json_path: Path
    repro_report: dict[str, Any]
    kramak_vs_plain_pass_delta: float | None
    kramak_vs_plain_scope_delta: float | None
    list_cost_usd: float
    list_cost_inr: float


def load_kramak_bench_summary(kramak_dir: Path) -> KramakBenchReproSummary | None:
    """Load Kramak Bench's latest results.json and embedded reproduction_2602_11988 block."""
    bench_dir = kramak_dir / "bench"
    if not bench_dir.exists():
        return None

    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=kramak_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    status = subprocess.run(
        ["git", "status", "--porcelain", "bench"],
        cwd=kramak_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    head_sha = head.stdout.strip() if head.returncode == 0 else "uncommitted-local-kramak-bench"
    bench_dirty = bool(status.stdout.strip()) if status.returncode == 0 else True

    live_candidates = sorted(
        (bench_dir / "results").glob("*/results.json"),
        key=lambda p: (0 if p.parent.name == "fixture_demo" else 1, p.parent.name),
        reverse=True,
    )
    if not live_candidates:
        return None
    res_path = live_candidates[0]
    data: dict[str, Any] = json.loads(res_path.read_text(encoding="utf-8"))
    repro = data.get("reproduction_2602_11988")
    if not isinstance(repro, dict):
        return None

    pass_delta: float | None = None
    scope_delta: float | None = None
    for comp in data.get("comparisons", []):
        if comp.get("contrast") == "kramak_vs_plain" and comp.get("agent") == "claude_code":
            if comp.get("metric") == "pass_hat_1":
                pass_delta = float(comp["value"])
            elif comp.get("metric") == "out_of_scope_files":
                scope_delta = float(comp["value"])

    budget = data.get("pilot_budget", {})
    list_inr = float(budget.get("list_cost_inr", 0.0))
    list_usd = round(list_inr / 92.95, 6) if list_inr > 0 else 0.0
    return KramakBenchReproSummary(
        host_commit_sha=head_sha,
        bench_uncommitted=bench_dirty,
        results_json_path=res_path,
        repro_report=repro,
        kramak_vs_plain_pass_delta=pass_delta,
        kramak_vs_plain_scope_delta=scope_delta,
        list_cost_usd=list_usd,
        list_cost_inr=list_inr,
    )
