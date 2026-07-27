import ast
import os
from pathlib import Path

ROOT = Path(".")
IGNORE = {
    "venv",
    ".venv",
    "__pycache__",
    ".git",
    "migrations",
    "node_modules",
    "staticfiles",
}

errors = []
checked = 0

for root, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in IGNORE]

    for file in files:
        if not file.endswith(".py"):
            continue

        path = Path(root) / file

        try:
            source = path.read_text(encoding="utf8")
            ast.parse(source)

        except Exception as e:
            errors.append((str(path), str(e)))

        checked += 1

print("="*70)
print("ELIMU AI HEALTH CHECK")
print("="*70)

print(f"\nFiles checked: {checked}")

if errors:
    print(f"\nErrors found: {len(errors)}\n")

    for file, err in errors:
        print(file)
        print(err)
        print("-"*70)

else:
    print("\nNo syntax errors found.")