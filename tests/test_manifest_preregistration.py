"""Tests for PROTOCOL.md SHA lock, manifest loading, and git ancestry verification."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from reprolog.manifest import (
    claims_and_tolerance_digest,
    load_manifest,
    sha256_file,
    verify_pre_registration,
)
from reprolog.schemas import ReproManifest


def _init_git_repo(repo_dir: Path) -> None:
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "test@reprolog.local"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "ReproLog Tester"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )


def _commit_file(repo_dir: Path, filename: str, content: str, msg: str) -> str:
    (repo_dir / filename).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", filename], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", msg], cwd=repo_dir, check=True, capture_output=True)
    res = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def test_load_fixture_manifests_and_protocol_hash() -> None:
    proto = Path("PROTOCOL.md")
    schema = Path("contracts/repro_manifest.schema.json")
    expected_sha = sha256_file(proto)

    for rid in ("holdout", "kramak_bench", "probescope"):
        m = load_manifest(Path(f"tests/fixtures/manifests/{rid}.yaml"), schema_path=schema)
        assert m.protocol_sha256 == expected_sha
        st = verify_pre_registration(m, protocol_path=proto)
        assert st.verified is True
        assert st.protocol_hash_matches is True
        assert st.timestamps_ordered is True
        assert len(claims_and_tolerance_digest(m)) == 64


def test_git_ancestry_passes_when_prereg_precedes_run(tmp_path: Path) -> None:
    repo = tmp_path / "host"
    repo.mkdir()
    _init_git_repo(repo)
    sha_pre = _commit_file(repo, "prereg.yaml", "claims: v1\n", "commit prereg")
    sha_run = _commit_file(repo, "results.json", "{}\n", "commit run")

    base_manifest = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    updated = base_manifest.model_copy(
        update={
            "pre_reg_commit_sha": sha_pre,
            "pinned_commit": sha_run,
            "verification_level": "V1",
        }
    )
    st = verify_pre_registration(
        updated,
        protocol_path=Path("PROTOCOL.md"),
        host_repo_dir=repo,
        require_git_ancestry=True,
    )
    assert st.verified is True
    assert st.git_ancestry_verified is True
    assert st.mode == "git_ancestry"


def test_git_ancestry_fails_when_prereg_is_later_commit(tmp_path: Path) -> None:
    repo = tmp_path / "host"
    repo.mkdir()
    _init_git_repo(repo)
    sha_run = _commit_file(repo, "results.json", "{}\n", "commit run first")
    sha_pre = _commit_file(repo, "prereg.yaml", "claims: posthoc\n", "posthoc prereg")

    base_manifest = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    bad = base_manifest.model_copy(
        update={
            "pre_reg_commit_sha": sha_pre,
            "pinned_commit": sha_run,
            "verification_level": "V1",
        }
    )
    st = verify_pre_registration(
        bad,
        protocol_path=Path("PROTOCOL.md"),
        host_repo_dir=repo,
        require_git_ancestry=True,
    )
    assert st.verified is False
    assert st.git_ancestry_verified is False


def test_rejects_protocol_tampering_and_reversed_timestamps() -> None:
    base = load_manifest(Path("tests/fixtures/manifests/probescope.yaml"))
    tampered = base.model_copy(update={"protocol_sha256": "0" * 64})
    st_hash = verify_pre_registration(tampered, protocol_path=Path("PROTOCOL.md"))
    assert st_hash.verified is False
    assert st_hash.protocol_hash_matches is False

    reversed_ts = base.model_copy(
        update={
            "pre_registered_at": "2026-01-18T12:00:00Z",
            "first_run_started_at": "2026-01-18T11:00:00Z",
        }
    )
    st_ts = verify_pre_registration(reversed_ts, protocol_path=Path("PROTOCOL.md"))
    assert st_ts.verified is False
    assert st_ts.timestamps_ordered is False


def test_rejects_invalid_arxiv_or_floating_commit() -> None:
    base = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    with pytest.raises(ValueError, match="arXiv"):
        ReproManifest.model_validate({**base.model_dump(), "paper_arxiv": "bad-id"})
    with pytest.raises(ValueError, match="Commit reference"):
        ReproManifest.model_validate({**base.model_dump(), "pinned_commit": "main"})
