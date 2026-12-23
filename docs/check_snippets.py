#!/usr/bin/env python3
"""Check that the code shown in docs/ is the code that CI compiles.

A block after an HTML comment naming a file must appear verbatim in that file, and every Yerux block of the
tutorial needs such a comment.
"""
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
marker = re.compile(r"^<!-- (\S+) -->$")
bad = 0
blocks = 0
for page in sorted((root / "docs").rglob("*.md")):
    lines = page.read_text(encoding="utf-8").split("\n")
    at = 0
    while at < len(lines):
        if not lines[at].startswith("```"):
            at += 1
            continue
        end = lines.index("```", at + 1)
        source = marker.match(lines[at - 1]) if at else None
        where = f"{page.relative_to(root)}:{at + 1}"
        if source:
            blocks += 1
            body = "\n".join(lines[at + 1:end])
            target = root / source[1]
            if not target.is_file() or body not in target.read_text(encoding="utf-8"):
                print(f"{where}: not in {source[1]}")
                bad += 1
        elif lines[at] == "```yerux" and "tutorial" in page.parts:
            print(f"{where}: Yerux code without a source comment")
            bad += 1
        at = end + 1
print(f"{blocks} snippets checked, {bad} wrong")
sys.exit(1 if bad else 0)
