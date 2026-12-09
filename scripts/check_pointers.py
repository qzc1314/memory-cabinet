#!/usr/bin/env python3
"""Verify that every path mentioned in the memory desk actually exists.

The rule this enforces: **a pointer that cannot be resolved is worse than no
pointer**, because it makes the agent believe it has read something it has not.

Two lessons from the original system are baked in here:

1.  Report how many pointers were checked. A checker that says "all good"
    without a count can be silently checking nothing. (The prototype once
    verified four files and called it a full pass.)
2.  Fail loudly on zero. An empty result set is an error, not success.

Usage:
    python check_pointers.py [--root DIR] [--verbose]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

FENCE = re.compile(r"^\s*(```|~~~)")
INLINE = re.compile(r"`([^`\n]{1,200})`")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]{1,300})\)")
LOOKS_LIKE_PATH = re.compile(r"(\.(md|py|json|jsonl|txt|png|jpg|yaml|yml|csv|ps1|cmd)$)|[\\/]")
# A bare extension (".md") is prose about a file type, not a pointer to one.
BARE_EXTENSION = re.compile(r"^\.[a-z0-9]{1,6}$")
SKIP_SCHEMES = ("http://", "https://", "mailto:", "file://", "#", "data:")


def iter_candidates(path: Path):
    """Yield (line_number, raw_target) for every path-like reference."""
    in_fence = False
    for number, line in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in LINK.finditer(line):
            yield number, match.group(1)
        for match in INLINE.finditer(line):
            yield number, match.group(1)


def resolve(root: Path, source: Path, target: str) -> Path | None:
    cleaned = target.strip().strip("`").split("#", 1)[0].strip()
    if not cleaned or cleaned.startswith(SKIP_SCHEMES) or not LOOKS_LIKE_PATH.search(cleaned):
        return None
    # Command lines live in backticks too ("python scripts/mem.py card ...").
    # A pointer is a single token; anything with whitespace is an invocation.
    if any(character.isspace() for character in cleaned):
        return None
    if BARE_EXTENSION.match(cleaned):
        return None
    cleaned = cleaned.replace("\\", "/")
    for base in (root, root / source.parent, root / "scripts"):
        candidate = (base / cleaned).resolve()
        if candidate.exists():
            return candidate
    return (root / cleaned).resolve()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="memory desk root (default: current directory)")
    parser.add_argument("--verbose", action="store_true", help="print every resolved pointer")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR  root is not a directory: {root}")
        return 2

    checked = 0
    missing: list[tuple[Path, int, str]] = []
    for markdown in sorted(root.rglob("*.md")):
        if any(part.startswith(".") for part in markdown.relative_to(root).parts):
            continue
        for number, target in iter_candidates(markdown):
            resolved = resolve(root, markdown.relative_to(root), target)
            if resolved is None:
                continue
            checked += 1
            if not resolved.exists():
                missing.append((markdown.relative_to(root), number, target.strip()))
            elif args.verbose:
                print(f"  ok   {markdown.relative_to(root)}:{number}  {target.strip()}")

    print(f"pointers checked: {checked}")
    if checked == 0:
        print("ERROR  no pointers were checked at all - the scan is probably broken")
        return 2
    if missing:
        print(f"dangling: {len(missing)}")
        for file, number, target in missing:
            print(f"  MISSING  {file}:{number}  {target}")
        return 1

    print("dangling: 0")
    print("OK")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    raise SystemExit(main())
