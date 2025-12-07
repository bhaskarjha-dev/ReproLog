"""Cross-platform task runner mirroring all Makefile targets on Windows and Linux."""

from __future__ import annotations

import subprocess
import sys


def _run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        raise SystemExit(res.returncode)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/tasks.py <setup|check|test|demo|eval|report|evidence>")
        raise SystemExit(2)

    target = sys.argv[1]
    if target == "setup":
        _run(["uv", "sync", "--dev"])
        _run(["uv", "lock", "--check"])
    elif target == "test":
        _run(["uv", "run", "--no-sync", "pytest"])
    elif target == "check":
        _run(["uv", "lock", "--check"])
        _run(["uv", "run", "--no-sync", "ruff", "format", "--check", "src", "tests", "scripts"])
        _run(["uv", "run", "--no-sync", "ruff", "check", "src", "tests", "scripts"])
        _run(["uv", "run", "--no-sync", "pyrefly", "check"])
        _run(["uv", "run", "--no-sync", "zizmor", ".github"])
        _run(["uv", "run", "--no-sync", "python", "scripts/hygiene_check.py"])
        _run(["uv", "run", "--no-sync", "pytest"])
    elif target == "demo":
        _run(["uv", "run", "--no-sync", "reprolog", "demo"])
    elif target == "eval":
        _run(["uv", "run", "--no-sync", "reprolog", "eval"])
    elif target == "report":
        _run(["uv", "run", "--no-sync", "reprolog", "report"])
    elif target == "evidence":
        _run(["uv", "run", "--no-sync", "reprolog", "evidence"])
    else:
        print(f"Unknown target: {target}")
        raise SystemExit(2)


if __name__ == "__main__":
    main()
