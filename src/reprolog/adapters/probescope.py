"""Read adapter for ProbeScope (arXiv:2406.00799 TaskTracker reproduction)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ProbeScopeReproSummary:
    results_json_path: Path
    payload: dict[str, Any]


def load_probescope_summary(probescope_dir: Path) -> ProbeScopeReproSummary | None:
    p = probescope_dir / "results" / "reprolog_taskdrift" / "repro_taskdrift_summary.json"
    if not p.exists():
        return None
    return ProbeScopeReproSummary(results_json_path=p, payload=json.loads(p.read_text(encoding="utf-8")))
