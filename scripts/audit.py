#!/usr/bin/env python3
"""The full physical: run after every context compaction, before touching anything.

`doctor.py` is the daily check — pointers and structure. This one is heavier, and
it exists because of a specific failure mode:

    Compaction is a change of reign. The incoming agent remembers the conclusions
    but not that some of them were patches. A patch that was never reconciled
    reads exactly like a rule.

So this audit looks for the traces patches leave behind: scripts the manual never
registered, files nobody points at, conclusions past their review date, and rules
whose stated count no longer matches the file.

Usage:
    python audit.py [--root DIR]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

SCRIPT_MENTION = re.compile(r"([A-Za-z_][\w\-]*\.py)")
CARD_DATE = re.compile(r"记录日期：\s*(\d{4})-(\d{2})-(\d{2})")


def run_doctor(root: Path) -> tuple[bool, str]:
    here = Path(__file__).resolve().parent
    completed = subprocess.run(
        [sys.executable, str(here / "doctor.py"), "--root", str(root)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    tail = ""
    if completed.returncode != 0:
        tail = "\n".join(completed.stdout.strip().splitlines()[1:]) or completed.stderr.strip()
    return completed.returncode == 0, tail


def check_scripts(root: Path) -> list[str]:
    scripts = root / "scripts"
    if not scripts.is_dir():
        return []
    actual = {path.name for path in scripts.glob("*.py")}
    manual = root / "_操作手册.md"
    text = manual.read_text(encoding="utf-8-sig", errors="replace") if manual.exists() else ""
    mentioned = set(SCRIPT_MENTION.findall(text))

    problems = []
    for name in sorted(actual - mentioned):
        problems.append(f"script exists but the manual never registers it: scripts/{name}")
    for name in sorted(mentioned - actual):
        problems.append(f"the manual registers a script that does not exist: scripts/{name}")
    return problems


def check_orphans(root: Path) -> list[str]:
    """Root markdown that no other root markdown points at."""
    root_files = [path for path in root.glob("*.md") if path.is_file()]
    if len(root_files) < 2:
        return []
    haystack = "\n".join(
        path.read_text(encoding="utf-8-sig", errors="replace") for path in root_files
    )
    problems = []
    for path in root_files:
        # Count mentions outside the file itself.
        others = haystack.count(path.name) - path.read_text(encoding="utf-8-sig", errors="replace").count(path.name)
        if others <= 0 and path.name not in {"_索引.md"}:
            problems.append(f"no other file points at {path.name} - orphan or missing from the index")
    return problems


def check_stale(root: Path, config: dict) -> list[str]:
    cards = root / config.get("cards", "_卡片库.md")
    if not cards.exists():
        return []
    limit = int(config.get("review_days", 90))
    problems = []
    text = cards.read_text(encoding="utf-8-sig", errors="replace")
    for block in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        title = block.splitlines()[0][:40]
        match = CARD_DATE.search(block)
        if not match:
            problems.append(f"card without a review date: {title}")
            continue
        try:
            stamped = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            problems.append(f"card with an invalid date: {title}")
            continue
        age = (date.today() - stamped).days
        if age > limit:
            problems.append(f"card {age} days past review: {title}")
    return problems


NUMERALS = {
    "零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}
SECTION_NUMBER = re.compile(r"^##\s+([零一二三四五六七八九十]+)\s*·", re.MULTILINE)


def chinese_number(text: str) -> int | None:
    """Parse 零 to 九十九, so a manual may be longer than ten sections."""
    if text in NUMERALS:
        return NUMERALS[text]
    if "十" not in text:
        return None
    left, _, right = text.partition("十")
    tens = NUMERALS.get(left, 1) if left else 1
    ones = NUMERALS.get(right, 0) if right else 0
    if left and left not in NUMERALS:
        return None
    if right and right not in NUMERALS:
        return None
    return tens * 10 + ones


def check_counts(root: Path, config: dict) -> list[str]:
    """Section numbers must be sequential: no gaps and no repeats.

    This is not cosmetic. A patch that inserts a section without renumbering makes
    every "见 §五" reference in the desk silently point at the wrong place, and
    nothing else would notice.
    """
    manual = root / "_操作手册.md"
    if not manual.exists():
        return []
    text = manual.read_text(encoding="utf-8-sig", errors="replace")
    parsed = [chinese_number(name) for name in SECTION_NUMBER.findall(text)]
    numbers = [value for value in parsed if value is not None]
    if not numbers:
        return ["the manual has no numbered sections - headings lost their numbers"]
    expected = list(range(numbers[0], numbers[0] + len(numbers)))
    if numbers != expected:
        return [f"manual section numbers are not sequential: got {numbers}, expected {expected}"]
    return []


def normalize(line: str) -> str:
    """Compare prose, not punctuation: editors disagree about quotes and emphasis."""
    for token in ('**', '`', ' ', '"', "'", '“', '”', '‘', '’', '「', '」', '《', '》'):
        line = line.replace(token, '')
    return line


def check_rituals(root: Path, config: dict) -> list[str]:
    """The schedule table must match desk.json, row for row.

    Detecting "the same rule written twice, one copy updated" is not reliably
    automatable. Eliminating the second copy is: the table is generated from
    desk.json, and this check refuses any drift between them.
    """
    rituals = config.get("rituals") or []
    if not rituals:
        return []
    manual = root / "_操作手册.md"
    if not manual.exists():
        return ["desk.json declares rituals but _操作手册.md is missing"]
    text = manual.read_text(encoding="utf-8-sig", errors="replace")
    flat = normalize(text)
    problems = []
    for item in rituals:
        when = str(item.get("when", "")).strip()
        action = str(item.get("do", "")).strip()
        if not when or not action:
            problems.append(f"malformed ritual entry in desk.json: {item}")
            continue
        if normalize(when) not in flat:
            problems.append(f"ritual '{when}' is in desk.json but never appears in the manual")
        elif normalize(f"{when}|{action}") not in flat:
            problems.append(
                f"ritual '{when}' drifted: the manual does not carry '{action}' verbatim"
            )
    return problems


PLACEHOLDER_DATE = re.compile(r"【\s*YYYY")
DEFAULT_EXEMPT = ("_操作手册.md", "_决策_附件.md")


def check_placeholders(root: Path, config: dict) -> list[str]:
    """No live date placeholder may survive initialization.

    Found by using the desk: a fresh install left `【YYYY-MM-DD】 · 建立本桌面`
    in the changelog, and every checker still reported green. A placeholder that
    survives looks exactly like a real record.

    Only date placeholders are flagged — content tables (`【词 1】` and friends)
    are legitimately blank until someone has something to put there. The rules
    documents are exempt: they carry the format, not a record.
    """
    exempt = set(config.get("placeholder_exempt", DEFAULT_EXEMPT))
    problems = []
    for path in sorted(root.glob("*.md")):
        if path.name in exempt:
            continue
        try:
            lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except OSError:
            continue
        for number, line in enumerate(lines, 1):
            if PLACEHOLDER_DATE.search(line):
                problems.append(f"{path.name}:{number} still carries a date placeholder")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--record", action="store_true", help="append a one-line record to the changelog")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    config_path = root / "desk.json"
    config = json.loads(config_path.read_text(encoding="utf-8-sig")) if config_path.exists() else {}

    healthy, doctor_detail = run_doctor(root)
    groups = [
        ("doctor", [] if healthy else ["failed"]),
        ("scripts", check_scripts(root)),
        ("orphans", check_orphans(root)),
        ("stale", check_stale(root, config)),
        ("counts", check_counts(root, config)),
        ("rituals", check_rituals(root, config)),
        ("placeholders", check_placeholders(root, config)),
    ]

    failures = 0
    for label, problems in groups:
        if problems:
            failures += 1
            print(f"[{label}] {len(problems)} problem(s)")
            for problem in problems:
                print(f"    {problem}")
            if label == "doctor" and doctor_detail:
                for line in doctor_detail.splitlines():
                    print(f"      {line}")
        else:
            print(f"[{label}] ok")

    if args.record:
        changelog = root / config.get("changelog", "_修改日志.md")
        if changelog.exists():
            verdict = "PASS" if failures == 0 else f"FAIL({failures})"
            with changelog.open("a", encoding="utf-8") as handle:
                handle.write(f"- {date.today().isoformat()} · 压缩后体检 {verdict}（audit.py）\n")
            print(f"recorded in {changelog.name}")

    print("-" * 52)
    if failures:
        print(f"AUDIT: FAIL ({failures}) - fix these before trusting the desk after compaction")
        return 1
    print("AUDIT: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    raise SystemExit(main())
