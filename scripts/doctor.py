#!/usr/bin/env python3
"""One command that runs every check and prints one verdict.

Agents are lazy about running four separate scripts. A single entry point with a
single exit code is the difference between a discipline and a good intention.

Usage:
    python doctor.py [--root DIR] [--max-age 7]
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

CHECKS = (
    ("pointers", "check_pointers.py"),
    ("structure", "check_structure.py"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="memory desk root (default: current directory)")
    parser.add_argument("--max-age", type=int, default=7)
    args = parser.parse_args(argv)

    here = Path(__file__).resolve().parent
    failures: list[str] = []

    for label, script in CHECKS:
        path = here / script
        if not path.exists():
            print(f"[{label}] SKIP  missing {script}")
            failures.append(label)
            continue
        command = [sys.executable, str(path), "--root", args.root]
        if label == "structure":
            command += ["--max-age", str(args.max_age)]
        completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        first_line = (completed.stdout or completed.stderr).strip().splitlines()
        summary = first_line[0] if first_line else "(no output)"
        verdict = "PASS" if completed.returncode == 0 else "FAIL"
        print(f"[{label}] {verdict}  {summary}")
        if completed.returncode != 0:
            failures.append(label)
            for line in completed.stdout.strip().splitlines()[1:]:
                print(f"          {line}")

    print("-" * 52)
    if failures:
        print(f"DOCTOR: FAIL ({', '.join(failures)})")
        return 1
    print("DOCTOR: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    raise SystemExit(main())
