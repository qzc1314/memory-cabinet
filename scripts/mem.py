#!/usr/bin/env python3
"""The data plane: append to the big files so the agent never hand-edits them.

Hand-maintaining a growing card library costs context and goes stale. The rule
in the original system was: the agent edits the *control plane* (rules), a script
edits the *data plane* (records). This is that script.

Usage:
    python mem.py card "Title" --body "what was verified, and how"
    python mem.py hypothesis "an unverified guess" [--test "how to verify it"]
    python mem.py log "what changed" [--why "why it changed"]

All writes are append-only. Nothing here rewrites or deletes existing lines.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ID = re.compile(r"C-(\d{3})")


def config(root: Path) -> dict:
    path = root / "desk.json"
    if not path.exists():
        raise SystemExit(f"desk.json not found in {root}")
    return json.loads(path.read_text(encoding="utf-8"))


def next_id(text: str) -> str:
    numbers = [int(match) for match in ID.findall(text)] or [0]
    return f"C-{max(numbers) + 1:03d}"


def append(root: Path, name: str, block: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    separator = "" if not existing or existing.endswith("\n\n") else ("\n" if existing.endswith("\n") else "\n\n")
    path.write_text(existing + separator + block + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    subparsers = parser.add_subparsers(dest="command", required=True)

    card = subparsers.add_parser("card", help="append a verified conclusion")
    card.add_argument("title")
    card.add_argument("--body", default="", help="evidence: what was measured, on which sample")

    guess = subparsers.add_parser("hypothesis", help="append an unverified guess")
    guess.add_argument("text")
    guess.add_argument("--test", dest="test", default="", help="how it would be verified")

    change = subparsers.add_parser("log", help="append an amendment record")
    change.add_argument("text")
    change.add_argument("--why", default="")

    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    names = config(root)
    today = date.today().isoformat()

    if args.command == "card":
        target = names.get("cards", "_卡片库.md")
        block = f"## {args.title}\n\n- 记录日期：{today}\n- 证据：{args.body or '（待补）'}\n"
    elif args.command == "hypothesis":
        target = names.get("hypotheses", "_假设.md")
        path = root / target
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        identifier = next_id(text)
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
