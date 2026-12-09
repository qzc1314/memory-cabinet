#!/usr/bin/env python3
"""The data plane: read and write the big files so the agent never loads them whole.

Reading a 900-line card library to find one conclusion costs more context than the
answer is worth. This script gives you three cheap verbs instead:

    list   — every card as `id · title · line count`, no bodies
    get    — one card's body, by id
    stats  — how many lines each layer currently occupies

and three write verbs, so the agent never hand-edits a growing file:

    card / hypothesis / log — append-only, ids assigned automatically

The rule from the prototype: the agent edits the *control plane* (rules); the data
plane goes through a script, because hand-maintaining large files costs context and
always drifts.

Usage:
    python mem.py list
    python mem.py get 卡_003
    python mem.py stats
    python mem.py card "Title" --body "what was measured, on which sample"
    python mem.py hypothesis "an unverified guess" --test "how to verify it"
    python mem.py log "what changed" --why "why it changed"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

CARD_ID = re.compile(r"^## 卡_(\d{3}) · (.+)$", re.MULTILINE)
HYPOTHESIS_ID = re.compile(r"C-(\d{3})")
DATE_STAMP = re.compile(r"记录日期：\s*(\d{4})-(\d{2})-(\d{2})")
HEADING = re.compile(r"^##\s+", re.MULTILINE)


def config(root: Path) -> dict:
    path = root / "desk.json"
    if not path.exists():
        raise SystemExit(f"desk.json not found in {root}")
    with path.open(encoding="utf-8-sig") as handle:
        return json.load(handle)


def cards(path: Path) -> tuple[str, list[tuple[str, str, str]]]:
    if not path.exists():
        return "", []
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    hits = list(CARD_ID.finditer(text))
    found = []
    for index, match in enumerate(hits):
        end = hits[index + 1].start() if index + 1 < len(hits) else len(text)
        found.append((f"卡_{match.group(1)}", match.group(2).strip(), text[match.start() : end].strip()))
    return text, found


def next_card(text: str) -> str:
    numbers = [int(match.group(1)) for match in CARD_ID.finditer(text)] or [0]
    return f"卡_{max(numbers) + 1:03d}"


def next_hypothesis(text: str) -> str:
    numbers = [int(match.group(1)) for match in HYPOTHESIS_ID.finditer(text)] or [0]
    return f"C-{max(numbers) + 1:03d}"


def append(root: Path, name: str, block: str) -> Path:
    path = root / name
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    separator = "" if not existing or existing.endswith("\n\n") else ("\n" if existing.endswith("\n") else "\n\n")
    path.write_text(existing + separator + block + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list cards: id, title, line count (no bodies)")
    getter = sub.add_parser("get", help="print one card by id, e.g. 卡_003")
    getter.add_argument("card_id")
    sub.add_parser("stats", help="line counts per layer")

    card = sub.add_parser("card", help="append a verified conclusion")
    card.add_argument("title")
    card.add_argument("--body", default="", help="evidence: what was measured, on which sample")

    guess = sub.add_parser("hypothesis", help="append an unverified guess")
    guess.add_argument("text")
    guess.add_argument("--test", dest="test", default="", help="how it would be verified")

    change = sub.add_parser("log", help="append an amendment record")
    change.add_argument("text")
    change.add_argument("--why", default="")

    stale = sub.add_parser("stale", help="list cards past their review date (see desk.json review_days)")
    stale.add_argument("--days", type=int, default=None, help="override desk.json review_days")

    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    names = config(root)
    today = date.today().isoformat()

    if args.command == "list":
        _, found = cards(root / names.get("cards", "_卡片库.md"))
        print(f"{len(found)} card(s)")
        for identifier, title, body in found:
            print(f"  {identifier}  {title[:46]:<46} {body.count(chr(10)) + 1:3d} lines")
        return 0

    if args.command == "get":
        _, found = cards(root / names.get("cards", "_卡片库.md"))
        wanted = args.card_id.strip()
        for identifier, _title, body in found:
            if identifier == wanted:
                print(body)
                return 0
        print(f"card not found: {wanted}")
        return 1

    if args.command == "stats":
        targets = [
            ("index", names.get("index", "_索引.md")),
            ("handoff", names.get("handoff", "_交接.md")),
            ("decision", names.get("decision", "_决策.md")),
            ("cards", names.get("cards", "_卡片库.md")),
            ("hypotheses", names.get("hypotheses", "_假设.md")),
            ("changelog", names.get("changelog", "_修改日志.md")),
        ]
        for label, name in targets:
            path = root / name
            count = len(path.read_text(encoding="utf-8-sig", errors="replace").splitlines()) if path.exists() else 0
            print(f"  {label:<11} {count:5d} lines  {name}")
        return 0

    if args.command == "stale":
        limit = args.days if args.days is not None else int(names.get("review_days", 90))
        _, found = cards(root / names.get("cards", "_卡片库.md"))
        today = date.today()
        old = []
        for identifier, title, body in found:
            match = DATE_STAMP.search(body)
            if not match:
                old.append((identifier, title, "无日期"))
                continue
            try:
                stamped = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            except ValueError:
                old.append((identifier, title, "日期非法"))
                continue
            age = (today - stamped).days
            if age > limit:
                old.append((identifier, title, f"{age} 天"))
        if not old:
            print(f"all {len(found)} card(s) reviewed within {limit} days")
            return 0
        print(f"{len(old)} of {len(found)} card(s) past {limit} days:")
        for identifier, title, age in old:
            print(f"  {identifier}  {title[:44]:<44} {age}")
        return 1

    if args.command == "card":
        target = names.get("cards", "_卡片库.md")
        text, _ = cards(root / target)
        identifier = next_card(text)
        block = (
            f"## {identifier} · {args.title}\n\n"
            f"- 记录日期：{today}\n- 证据：{args.body or '（待补）'}\n"
        )
    elif args.command == "hypothesis":
        target = names.get("hypotheses", "_假设.md")
        path = root / target
        identifier = next_hypothesis(path.read_text(encoding="utf-8") if path.exists() else "")
        block = (
            f"## {identifier} · {args.text}\n\n"
            f"- 状态：未验证\n- 记录日期：{today}\n- 验证方式：{args.test or '（待补）'}\n"
        )
    else:
        target = names.get("changelog", "_修改日志.md")
        block = f"- {today} · {args.text}" + (f"（理由：{args.why}）" if args.why else "")

    written = append(root, target, block)
    print(f"appended to {target}")
    print(f"  file: {written}")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    raise SystemExit(main())
