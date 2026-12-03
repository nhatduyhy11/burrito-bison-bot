"""Check every tracked or non-ignored Python file with Ruff and basedpyright.

Run from the repository root: uv run --all-extras python scripts/check_python.py
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", "*.py"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    files = sorted({name for name in result.stdout.split("\0") if name and (ROOT / name).is_file()})
    if not files:
        print("No Python files to check.")
        return 0

    print(f"Checking {len(files)} Python files selected by Git.", flush=True)
    failed = False
    for name, command in (
        ("Ruff", ["ruff", "check", "--no-force-exclude"]),
        ("Basedpyright (standard)", ["basedpyright"]),
    ):
        print(f"\n{name}", flush=True)
        check = subprocess.run([*command, *files], cwd=ROOT, check=False)
        failed = failed or check.returncode != 0
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
