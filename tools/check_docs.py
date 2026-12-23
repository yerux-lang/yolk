#!/usr/bin/env python3
"""Fail when a public declaration of src/ has no `///` doc comment directly above it.

Public means `pub fn`, `pub struct`, `pub enum`, `pub const`, `pub type`, `pub trait`, every method of an `impl`
block that is not marked private by living in a module's private type, and every variant of a public enum.
"""
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
top = re.compile(r"^pub (fn|struct|enum|const|type|trait) ")
method = re.compile(r"^  fn ")
variant = re.compile(r"^  [A-Z][A-Za-z0-9]*[,(]?")
missing = 0
for path in sorted((root / "src").glob("*.yx")):
    lines = path.read_text(encoding="utf-8").split("\n")
    block = None  # "impl" for a public type, "enum" for a public enum, "skip" for private ones
    owner_public = {}
    for i, line in enumerate(lines):
        m = re.match(r"^(pub )?(struct|enum) ([A-Za-z0-9_]+)", line)
        if m:
            owner_public[m.group(3)] = bool(m.group(1))
    for i, line in enumerate(lines):
        if line.startswith("}"):
            block = None
            continue
        m = re.match(r"^impl (?:<[^>]*> *)?([A-Za-z0-9_]+) ?\{", line)
        if m and " for " not in line:
            block = "impl" if owner_public.get(m.group(1), False) else "skip"
            continue
        m = re.match(r"^pub enum ", line)
        if m and line.rstrip().endswith("{"):
            block = "enum"
            continue
        needs = False
        if top.match(line):
            needs = True
        elif block == "impl" and method.match(line):
            needs = True
        elif block == "enum" and variant.match(line):
            needs = True
        if needs:
            j = i - 1
            while j >= 0 and lines[j].strip().startswith("derive"):
                j -= 1
            if j < 0 or not lines[j].strip().startswith("///"):
                print(f"{path.relative_to(root)}:{i + 1}: no doc comment: {line.strip()}")
                missing += 1
sys.exit(1 if missing else 0)
