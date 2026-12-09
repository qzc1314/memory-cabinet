#!/usr/bin/env python3
"""Check the structural laws of the desk: size limits, layer discipline, staleness.

The laws enforced here come from real failures, not taste:

*   **Size limits.** A "read this before every task" file that grows past a page
    stops being read. The original L0 decision file must stay under 120 lines.
*   **State must not live in the stable layer.** A status note written into the
    index once cost a wrong answer weeks later, because a compressed context
    reads the index first and believes it.
*   **Handoffs go stale silently.** The handoff file carries a date; if it is
    old, everything built on it inherits the staleness.

Usage:
    python check_structure.py [--root DIR] [--max-age 7]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

DATE = re.compile(r"(20\d{2})-(\d{2})-(\d{2})")
STATE_HEADING = re.compile(r"^#{1,3}\s*(当前状态|现在在做什么|current status|now working)", re.IGNORECASE)
# A path that descends into a subdirectory, e.g. `_资料\方法\长视频.md` or `docs/x.md`.
NESTED_REF = re.compile(r"[`（(\s]([^\s`（）()]+[\\/][^\s`（）()]*\.md)[`）)\s]")
FENCE = re.compile(r"^\s*(```|~~~)")


def load_config(root: Path) -> dict:
    config_path = root / "desk.json"
    if not config_path.exists():
        return {}
    return json.loads(config_path.read_text(encoding="utf-8-sig"))


def count_lines(path: Path) -> int:
    return len(path.read_text(encoding="utf-8-sig", errors="replace").splitlines())


def newest_date(text: str) -> date | None:
    found = DATE.findall(text)
    if not found:
        return None
    candidates = []
    for year, month, day in found:
        try:
            candidates.append(date(int(year), int(month), int(day)))
        except ValueError:
            continue
    return max(candidates) if candidates else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="memory desk root (default: current directory)")
    parser.add_argument("--max-age", type=int, default=7, help="days before the handoff counts as stale")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    config = load_config(root)
    limits: dict[str, int] = config.get("limits", {})
    handoff_name: str | None = config.get("handoff")
    stable_layers: list[str] = config.get("stable_layers", [])
    problems: list[str] = []
    checks = 0

    for name, limit in limits.items():
        path = root / name
        checks += 1
        if not path.exists():
            problems.append(f"missing file listed in desk.json limits: {name}")
            continue
        actual = count_lines(path)
        if actual > limit:
            problems.append(f"{name} is {actual} lines, limit {limit} - split it or cut it")

    for name in stable_layers:
        path = root / name
        checks += 1
        if not path.exists():
            problems.append(f"missing stable-layer file: {name}")
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            if STATE_HEADING.match(line):
                problems.append(
                    f"{name}:{number} carries a live status section - state belongs in the handoff, "
                    "not in a stable layer"
                )

    if handoff_name:
        path = root / handoff_name
        checks += 1
        if not path.exists():
            problems.append(f"missing handoff file: {handoff_name}")
        else:
            content = path.read_text(encoding="utf-8-sig", errors="replace")
            if "YYYY-MM-DD" in content:
                problems.append(
                    f"{handoff_name} still carries the template date placeholder - set it to today "
                    "so staleness can be detected"
                )
            else:
                stamp = newest_date(content)
                if stamp is None:
                    problems.append(f"{handoff_name} carries no date - staleness cannot be detected")
                else:
                    age = (date.today() - stamp).days
                    if age > args.max_age:
                        problems.append(
                            f"{handoff_name} was last dated {stamp.isoformat()} ({age} days ago) - "
                            "everything below it may be stale"
                        )

    index_name = config.get("index")
    exceptions = {entry.replace("\\", "/") for entry in config.get("index_exceptions", [])}
    if index_name:
        path = root / index_name
        checks += 1
        if not path.exists():
            problems.append(f"missing index file: {index_name}")
        else:
            offenders: list[tuple[int, str]] = []
            in_fence = False
            for number, line in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
                if FENCE.match(line):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                for match in NESTED_REF.finditer(line):
                    target = match.group(1).replace("\\", "/")
                    if target in exceptions:
                        continue
                    offenders.append((number, target))
            if offenders:
                detail = ", ".join(f"line {n}: {t}" for n, t in offenders[:5])
                problems.append(
                    f"{index_name} names {len(offenders)} subdirectory file(s) directly ({detail}) - "
                    "the index lists departments, not their staff; put these on the department page, "
                    "or add the path to desk.json index_exceptions with a reason"
                )

    print(f"structure checks: {checks}")
    if checks == 0:
        print("ERROR  no checks ran - desk.json is missing or empty")
        return 2
    if problems:
        print(f"problems: {len(problems)}")
        for problem in problems:
            print(f"  FAIL  {problem}")
        return 1

    print("problems: 0")
    print("OK")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    raise SystemExit(main())
