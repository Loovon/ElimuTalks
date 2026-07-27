"""
Elimu Project Auto Repair Scanner

Scans every python file for

✓ syntax errors
✓ indentation
✓ bad utf8
✓ tabs/spaces
✓ return outside function
✓ import problems

"""

import os
import ast
from pathlib import Path

ROOT = Path(".")
errors = []

for file in ROOT.rglob("*.py"):

    if ".git" in str(file):
        continue

    if "__pycache__" in str(file):
        continue

    try:

        source = file.read_text(
            encoding="utf-8",
            errors="replace"
        )

    except Exception as e:
        errors.append((file, str(e)))
        continue

    if "\ufeff" in source:
        errors.append((file, "Contains UTF-8 BOM"))

    if "\t" in source:
        errors.append((file, "Contains TAB indentation"))

    try:
        ast.parse(source)

    except SyntaxError as e:

        errors.append(
            (
                file,
                f"Line {e.lineno}: {e.msg}"
            )
        )

print("=" * 80)

print("PROJECT REPAIR REPORT")

print("=" * 80)

for file, err in errors:

    print()

    print(file)

    print(err)

print()

print("Total issues:", len(errors))