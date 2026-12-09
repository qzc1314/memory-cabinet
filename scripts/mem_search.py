#!/usr/bin/env python3
"""Search the whole desk and return breadcrumbs instead of documents.

This is the script that saves the most context: instead of reading three files to
find one sentence, you get `file:line · section path · snippet` and then read only
that range.

Two rules inherited from the prototype:

1.  **No persistent index.** The corpus is a few megabytes; rebuilding takes under a
    second. A stale index is worse than no index, because a stale hit is believed.
2.  **Always print the file and line.** A hit you cannot jump to still costs a read.

Usage:
    python mem_search.py "关键词"
    python mem_search.py "P 值 卡死" --top 5 --context 3
    python mem_search.py "缺页" --path 记忆
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def split_terms(query: str) -> list[str]:
    raw = [part for part in re.split(r"\s+", query.strip()) if part]
    if len(raw) <= 1:
        raw = [query.strip()]
    return [term.lower() for term in raw if term]


def iter_sections(root: Path, needle_path: str | None):
    """Yield (path, start_line, section_title, [lines]) for each heading block."""
    for markdown in sorted(root.rglob("*.md")):
        relative = markdown.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if needle_path and needle_path not in str(relative).replace("\\", "/"):
            continue
        try:
            lines = markdown.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except OSError:
            continue
        title_path: list[str] = []
        start = 1
        block: list[str] = []
        for number, line in enumerate(lines, 1):
            heading = HEADING.match(line)
            if heading:
                if block:
                    yield relative, start, " / ".join(title_path) or "(top)", block
                level = len(heading.group(1))
                title_path = title_path[: level - 1] + [heading.group(2).strip()]
                start = number
                block = [line]
            else:
                block.append(line)
        if block:
            yield relative, start, " / ".join(title_path) or "(top)", block


def score(terms: list[str], text: str, length: int) -> float:
    """Cheap BM25-ish score: term frequency normalised by section length."""
    lowered = text.lower()
    total = 0.0
    for term in terms:
        frequency = lowered.count(term)
        if frequency == 0:
            continue
        total += frequency / (1.0 + math.log(1.0 + length / 20.0))
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--root", default=".", help="desk root (default: current directory)")
    parser.add_argument("--top", type=int, default=8)
    parser.add_argument("--context", type=int, default=2)
    parser.add_argument("--path", default=None, help="only search files whose path contains this")
    parser.add_argument("--files", action="store_true", help="list matching files only")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    terms = split_terms(args.query)
    if not terms:
        print("empty query")
        return 2

    hits = []
    for relative, start, section, block in iter_sections(root, args.path):
        text = "\n".join(block)
        value = score(terms, text, len(block))
        if value > 0:
            hits.append((value, relative, start, section, block))

    if not hits:
        print(f'no match for "{args.query}"')
        return 1

    hits.sort(key=lambda item: item[0], reverse=True)
    if args.files:
        counts = Counter(str(item[1]) for item in hits)
        for path, count in counts.most_common(args.top):
            print(f"{count:4d}  {path}")
        return 0

    for value, relative, start, section, block in hits[: args.top]:
        print(f"\n{relative}:{start}  ·  {section}   [{value:.2f}]")
        for offset, line in enumerate(block[: 1 + args.context * 2]):
            print(f"  {start + offset:5d}  {line[:160]}")
    print(f"\n{len(hits)} matching section(s); showing {min(args.top, len(hits))}")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    raise SystemExit(main())
