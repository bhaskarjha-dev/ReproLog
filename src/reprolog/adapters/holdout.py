"""Read adapter for Holdout (arXiv:2604.19298 IndiaFinBench reproduction)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class HoldoutReproSummary:
    """Normalized summary extracted from a local Holdout checkout."""

    host_commit_sha: str
    dirty_worktree: bool
    repro_json_path: Path | None
    payload: dict[str, Any]


def _git_head_sha(repo_dir: Path) -> tuple[str, bool]:
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    head_sha = sha.stdout.strip() if sha.returncode == 0 else "uncommitted-local-holdout"
    dirty = bool(status.stdout.strip()) if status.returncode == 0 else True
    return head_sha, dirty


def load_holdout_summary(holdout_dir: Path) -> HoldoutReproSummary | None:
    """Load Holdout's latest IndiaFinBench multi-model or baseline JSON if present."""
    if not holdout_dir.exists():
        return None
    head_sha, dirty = _git_head_sha(holdout_dir)

    candidates = sorted(
        (holdout_dir / "results" / "indiafinbench").glob("*/repro_indiafinbench_summary.json"),
        reverse=True,
    )
    if candidates:
        path = candidates[0]
        return HoldoutReproSummary(
            host_commit_sha=head_sha,
            dirty_worktree=dirty,
            repro_json_path=path,
            payload=json.loads(path.read_text(encoding="utf-8")),
        )

    baseline_candidates = sorted(
        (holdout_dir / "results" / "indiafinbench").glob("*/results.json"),
        reverse=True,
    )
    if baseline_candidates:
        path = baseline_candidates[0]
        return HoldoutReproSummary(
            host_commit_sha=head_sha,
            dirty_worktree=dirty,
            repro_json_path=path,
            payload=json.loads(path.read_text(encoding="utf-8")),
        )
    return None
