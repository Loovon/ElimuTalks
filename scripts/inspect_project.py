import os
import re
from pathlib import Path

ROOT = Path(".")

patterns = {
    "return outside function": r"^return\s",
    "pass only": r"^\s*pass\s*$",
    "TODO": r"TODO",
    "FIXME": r"FIXME",
    "print debug": r"print\(",
}

IGNORE = {
    ".git",
    "__pycache__",
    "venv",
    ".venv",
    "migrations",
    "node_modules",
}

for root, dirs, files in os.walk(ROOT):

    dirs[:] = [d for d in dirs if d not in IGNORE]

    for file in files:

        if not file.endswith(".py"):
            continue

        path = Path(root) / file

        with open(path, encoding="utf8") as f:

            lines = f.readlines()

        for i, line in enumerate(lines):

            for title, pattern in patterns.items():

                if re.search(pattern, line):

                    print(f"\n[{title}]")

                    print(path)

                    print("Line", i + 1)

                    print(line.strip())