"""Pre-registered manifest loading, protocol hashing, and git ancestry verification."""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from reprolog.schemas import ReproManifest, validate_against_schema


@dataclass(frozen=True)
class PreRegistrationStatus:
    """Outcome of checking whether claims and tolerances preceded runs."""

    verified: bool
    git_ancestry_verified: bool
    protocol_hash_matches: bool
    timestamps_ordered: bool
    claims_tolerance_sha256: str
    mode: str
    reason: str


def sha256_file(path: Path) -> str:
    """Return lowercase hex SHA-256 of a file with normalized LF line endings for text files."""
    raw = path.read_bytes()
    if path.suffix.lower() in {".md", ".yaml", ".yml", ".json", ".py", ".txt", ".csv"}:
        raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def claims_and_tolerance_digest(manifest: ReproManifest) -> str:
    """Compute deterministic SHA-256 over pre-registered claims, tolerances, and extension rule."""
    payload: dict[str, Any] = {
        "repro_id": manifest.repro_id,
        "paper_arxiv": manifest.paper_arxiv,
        "protocol_sha256": manifest.protocol_sha256,
        "extension_criterion": manifest.extension.falsification_criterion,
        "claims": [
            {
                "claim_id": c.claim_id,
                "metric": c.metric,
                "metric_kind": c.metric_kind,
                "expected_direction": c.expected_direction,
                "tolerance": c.tolerance.model_dump(mode="json"),
            }
            for c in manifest.claims
        ],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def load_manifest(
    manifest_path: Path,
    *,
    schema_path: Path | None = None,
) -> ReproManifest:
    """Load, validate against Draft 2020-12 schema (if present), and parse ReproManifest."""
    raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected YAML mapping in {manifest_path}")
    if schema_path is not None and schema_path.exists():
        validate_against_schema(raw, schema_path)
    return ReproManifest.model_validate(raw)


def _is_git_ancestor(repo_dir: Path, older_sha: str, newer_sha: str) -> tuple[bool, str]:
    if not (repo_dir / ".git").exists():
        return False, "missing_git_dir"
    if older_sha.startswith("uncommitted-") or newer_sha.startswith("uncommitted-"):
        return False, "uncommitted_reference"
    check_older = subprocess.run(
        ["git", "cat-file", "-e", f"{older_sha}^{{commit}}"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if check_older.returncode != 0:
        return False, f"missing_pre_reg_commit:{older_sha[:12]}"
    check_newer = subprocess.run(
        ["git", "cat-file", "-e", f"{newer_sha}^{{commit}}"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if check_newer.returncode != 0:
        return False, f"missing_pinned_commit:{newer_sha[:12]}"
    anc = subprocess.run(
        ["git", "merge-base", "--is-ancestor", older_sha, newer_sha],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if anc.returncode == 0:
        return True, "git_ancestry_verified"
    return False, f"{older_sha[:12]}_not_ancestor_of_{newer_sha[:12]}"


def verify_pre_registration(
    manifest: ReproManifest,
    *,
    protocol_path: Path,
    host_repo_dir: Path | None = None,
    require_git_ancestry: bool = False,
) -> PreRegistrationStatus:
    """Verify protocol SHA-256 lock, monotonic timestamps, and optional git commit ancestry."""
    actual_protocol_sha = sha256_file(protocol_path)
    protocol_ok = manifest.protocol_sha256 == actual_protocol_sha

    pre_dt = datetime.fromisoformat(manifest.pre_registered_at.replace("Z", "+00:00"))
    run_dt = datetime.fromisoformat(manifest.first_run_started_at.replace("Z", "+00:00"))
    timestamps_ok = pre_dt < run_dt

    digest = claims_and_tolerance_digest(manifest)

    git_ok = False
    git_reason = "no_host_checkout"
    if host_repo_dir is not None and host_repo_dir.exists():
        git_ok, git_reason = _is_git_ancestor(
            host_repo_dir, manifest.pre_reg_commit_sha, manifest.pinned_commit
        )
    elif (
        not manifest.pre_reg_commit_sha.startswith("uncommitted-")
        and not manifest.pinned_commit.startswith("uncommitted-")
        and manifest.verification_level == "V1"
    ):
        # Standalone CI without sibling repo checked out: immutable 40-char SHAs + timestamp order
        git_reason = "standalone_sha_pinned"

    if require_git_ancestry and not git_ok:
        return PreRegistrationStatus(
            verified=False,
            git_ancestry_verified=False,
            protocol_hash_matches=protocol_ok,
            timestamps_ordered=timestamps_ok,
            claims_tolerance_sha256=digest,
            mode=git_reason,
            reason=f"Git ancestry verification failed ({git_reason}).",
        )

    verified = protocol_ok and timestamps_ok
    if not protocol_ok:
        reason = (
            f"protocol_sha256 mismatch: manifest={manifest.protocol_sha256[:12]}, "
            f"PROTOCOL.md={actual_protocol_sha[:12]}"
        )
    elif not timestamps_ok:
        reason = (
            f"pre_registered_at ({manifest.pre_registered_at}) must strictly precede "
            f"first_run_started_at ({manifest.first_run_started_at})"
        )
    elif git_ok:
        reason = "Pre-registration protocol hash, timestamps, and git ancestry verified."
    else:
        reason = f"Pre-registration protocol hash and timestamps verified ({git_reason})."

    return PreRegistrationStatus(
        verified=verified,
        git_ancestry_verified=git_ok,
        protocol_hash_matches=protocol_ok,
        timestamps_ordered=timestamps_ok,
        claims_tolerance_sha256=digest,
        mode="git_ancestry" if git_ok else git_reason,
        reason=reason,
    )
