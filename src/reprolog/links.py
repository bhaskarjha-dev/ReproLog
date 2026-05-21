"""Pinned host commit SHA, link, and derived_from SHA-256 lineage verification."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from reprolog.manifest import sha256_file
from reprolog.schemas import ReproManifest

_HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
_FLOATING_REFS = {"main", "master", "head", "origin/main", "latest"}


@dataclass(frozen=True)
class LinkVerification:
    """Verification outcome for host commit pinning and artifact lineage."""

    passed: bool
    is_immutable_sha: bool
    host_checkout_present: bool
    commit_resolved_in_git: bool
    derived_hashes_valid: bool
    pinned_url: str
    errors: tuple[str, ...]


def is_valid_pinned_sha(commit_ref: str) -> bool:
    """Return True if commit_ref is a 40-char immutable git commit SHA (never a floating branch)."""
    if commit_ref.lower() in _FLOATING_REFS:
        return False
    return bool(_HEX40_RE.match(commit_ref))


def build_pinned_repo_url(repo_url: str, commit_ref: str, module_path: str | None = None) -> str:
    """Construct immutable tree/blob link from repository URL and pinned SHA."""
    base = repo_url.rstrip("/")
    if base.endswith(".git"):
        base = base[:-4]
    if is_valid_pinned_sha(commit_ref):
        if module_path:
            return f"{base}/blob/{commit_ref}/{module_path.lstrip('/')}"
        return f"{base}/tree/{commit_ref}"
    if module_path:
        return f"{base} ({commit_ref}: {module_path})"
    return f"{base} ({commit_ref})"


def verify_manifest_links(
    manifest: ReproManifest,
    *,
    repo_root: Path = Path("."),
    host_repo_dir: Path | None = None,
) -> LinkVerification:
    """Validate pinned commit immutability, host git commit presence, and derived_from hashes."""
    errors: list[str] = []
    immutable = is_valid_pinned_sha(manifest.pinned_commit)
    if manifest.verification_level == "V1" and not immutable:
        errors.append(
            f"V1 manifest '{manifest.repro_id}' requires immutable 40-char commit SHA, got {manifest.pinned_commit!r}"
        )

    if manifest.pinned_commit.lower() in _FLOATING_REFS:
        errors.append(f"Floating branch reference disallowed: {manifest.pinned_commit!r}")

    checkout_present = host_repo_dir is not None and (host_repo_dir / ".git").exists()
    commit_resolved = False
    if checkout_present and host_repo_dir is not None and immutable:
        proc = subprocess.run(
            ["git", "cat-file", "-e", f"{manifest.pinned_commit}^{{commit}}"],
            cwd=host_repo_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        commit_resolved = proc.returncode == 0
        if not commit_resolved:
            errors.append(
                f"Commit {manifest.pinned_commit[:12]} not found in host repo {host_repo_dir}"
            )

    derived_ok = True
    for src in manifest.derived_from:
        resolved = repo_root / src.path
        if not resolved.exists() and host_repo_dir is not None:
            alt = host_repo_dir / src.path
            if alt.exists():
                resolved = alt
        if not resolved.exists():
            # Allow standalone CI (without sibling checkouts) to skip relative ../sibling artifacts
            # when check_host_siblings=False (host_repo_dir is None) and that sibling root is absent.
            parts = Path(src.path).parts
            is_external_sibling = len(parts) >= 2 and parts[0] == ".."
            sibling_root_present = (
                (repo_root / ".." / parts[1]).exists() if is_external_sibling else True
            )
            if is_external_sibling and host_repo_dir is None and not sibling_root_present:
                continue
            derived_ok = False
            errors.append(f"Missing derived_from artifact: {src.path}")
            continue
        actual_sha = sha256_file(resolved)
        if actual_sha != src.sha256:
            derived_ok = False
            errors.append(
                f"SHA-256 mismatch for {src.path}: expected {src.sha256[:12]}, got {actual_sha[:12]}"
            )

    pinned_url = build_pinned_repo_url(manifest.host_repo_url, manifest.pinned_commit)
    return LinkVerification(
        passed=len(errors) == 0,
        is_immutable_sha=immutable,
        host_checkout_present=checkout_present,
        commit_resolved_in_git=commit_resolved,
        derived_hashes_valid=derived_ok,
        pinned_url=pinned_url,
        errors=tuple(errors),
    )
