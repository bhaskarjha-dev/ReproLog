"""Read adapter for ProbeScope (arXiv:2406.00799 TaskTracker reproduction)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ProbeScopeReproSummary:
    """Normalized summary extracted from a local ProbeScope checkout."""

    host_commit_sha: str
    dirty_worktree: bool
    results_json_path: Path
    payload: dict[str, Any]
    probes_results_path: Path | None = None
    probes_payload: dict[str, Any] | None = None


def load_probescope_summary(probescope_dir: Path) -> ProbeScopeReproSummary | None:
    """Load ProbeScope's latest reprolog_taskdrift and probe-controls JSON artifacts."""
    if not probescope_dir.exists():
        return None
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=probescope_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=probescope_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    head_sha = sha.stdout.strip() if sha.returncode == 0 else "uncommitted-local-probescope"
    dirty = bool(status.stdout.strip()) if status.returncode == 0 else True

    taskdrift_dir = probescope_dir / "results" / "reprolog_taskdrift"
    candidates = sorted(
        taskdrift_dir.glob("**/repro_taskdrift_summary.json"),
        reverse=True,
    )
    if not candidates:
        candidates = sorted(taskdrift_dir.glob("**/results.json"), reverse=True)
    for fallback in (
        taskdrift_dir / "repro_taskdrift_summary.json",
        taskdrift_dir / "results.json",
    ):
        if not candidates and fallback.exists():
            candidates = [fallback]
    if not candidates:
        return None
    res_path = candidates[0]

    probes_path = probescope_dir / "results" / "probes" / "results.json"
    probes_payload: dict[str, Any] | None = None
    resolved_probes_path: Path | None = None
    if probes_path.exists():
        resolved_probes_path = probes_path
        probes_payload = json.loads(probes_path.read_text(encoding="utf-8"))

    return ProbeScopeReproSummary(
        host_commit_sha=head_sha,
        dirty_worktree=dirty,
        results_json_path=res_path,
        payload=json.loads(res_path.read_text(encoding="utf-8")),
        probes_results_path=resolved_probes_path,
        probes_payload=probes_payload,
    )
