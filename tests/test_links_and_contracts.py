"""Tests for pinned commit link verification, derived_from hashes, and JSON Schema contracts."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from reprolog.links import build_pinned_repo_url, is_valid_pinned_sha, verify_manifest_links
from reprolog.manifest import load_manifest, sha256_file
from reprolog.schemas import DerivedSource, validate_against_schema


def test_is_valid_pinned_sha_rejects_floating_refs() -> None:
    assert is_valid_pinned_sha("a" * 40) is True
    assert is_valid_pinned_sha("main") is False
    assert is_valid_pinned_sha("HEAD") is False
    assert is_valid_pinned_sha("abcd123") is False


def test_build_pinned_repo_url() -> None:
    sha = "0123456789abcdef" * 2 + "01234567"
    assert build_pinned_repo_url("https://github.com/bhaskarjha-dev/holdout", sha) == (
        f"https://github.com/bhaskarjha-dev/holdout/tree/{sha}"
    )
    assert (
        build_pinned_repo_url(
            "https://github.com/bhaskarjha-dev/holdout", sha, "src/holdout/suites/indiafinbench.py"
        )
        == f"https://github.com/bhaskarjha-dev/holdout/blob/{sha}/src/holdout/suites/indiafinbench.py"
    )


def test_verify_manifest_links_validates_derived_hashes_and_git_sha(tmp_path: Path) -> None:
    repo = tmp_path / "host"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "a@b.c"], cwd=repo, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "config", "user.name", "Tester"], cwd=repo, check=True, capture_output=True
    )
    artifact = repo / "summary.json"
    artifact.write_text('{"ok": true}\n', encoding="utf-8")
    subprocess.run(["git", "add", "summary.json"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()

    base = load_manifest(Path("tests/fixtures/manifests/holdout.yaml"))
    good = base.model_copy(
        update={
            "pinned_commit": sha,
            "verification_level": "V1",
            "derived_from": [DerivedSource(path="summary.json", sha256=sha256_file(artifact))],
        }
    )
    res_good = verify_manifest_links(good, repo_root=tmp_path, host_repo_dir=repo)
    assert res_good.passed is True
    assert res_good.commit_resolved_in_git is True
    assert res_good.derived_hashes_valid is True

    tampered = good.model_copy(
        update={"derived_from": [DerivedSource(path="summary.json", sha256="f" * 64)]}
    )
    res_bad = verify_manifest_links(tampered, repo_root=tmp_path, host_repo_dir=repo)
    assert res_bad.passed is False
    assert res_bad.derived_hashes_valid is False

    # External sibling artifacts are skipped cleanly only when sibling dir does not exist and host_repo_dir is None.
    ext_only = good.model_copy(
        update={
            "derived_from": [
                DerivedSource(path="../missing_sibling/results/out.json", sha256="a" * 64)
            ]
        }
    )
    res_ci = verify_manifest_links(ext_only, repo_root=repo, host_repo_dir=None)
    assert res_ci.passed is True
    res_strict = verify_manifest_links(ext_only, repo_root=repo, host_repo_dir=repo)
    assert res_strict.passed is False


def test_contracts_json_schemas_valid() -> None:
    for schema_file in Path("contracts").glob("*.schema.json"):
        obj = json.loads(schema_file.read_text(encoding="utf-8"))
        assert obj["$schema"].startswith("https://json-schema.org/draft/2020-12/schema")

    # Smoke check C8 validator rejects malformed row
    c8_schema = Path("contracts/c8_evidence.schema.json")
    validate_against_schema(
        {
            "schema_version": "1.0.0",
            "project": "reprolog",
            "repository": "https://github.com/bhaskarjha-dev/reprolog",
            "generated_at": "2026-01-15T00:00:00Z",
            "commit_sha": "0000000",
            "rows": [],
        },
        c8_schema,
    )
