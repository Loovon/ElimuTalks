from pathlib import Path

ROOT = Path(".")

fixed = 0

for file in ROOT.rglob("*.py"):

    text = file.read_text(
        encoding="utf-8",
        errors="replace"
    )

    original = text

    # remove BOM
    text = text.replace("\ufeff", "")

    # tabs -> spaces
    text = text.replace("\t", "    ")

    # remove trailing spaces
    text = "\n".join(
        line.rstrip()
        for line in text.splitlines()
    )

    if text != original:

        file.write_text(
            text,
            encoding="utf-8"
        )

        fixed += 1

print(f"Fixed {fixed} files")