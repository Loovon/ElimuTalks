# forum/management/commands/index_elimu_catalog.py
#
# Loads elimu_catalog.json into a fast in-memory search index
# stored at C:/Users/Lootus/MyAgent/elimu_index.json
# (a pre-processed version optimised for the AI to search quickly).
#
# Run after crawl_elimu_library.py:
#   python config/crawl_elimu_library.py
#   python manage.py index_elimu_catalog

import json
import pathlib
from django.core.management.base import BaseCommand

CATALOG   = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_catalog.json")
INDEX_OUT = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_index.json")


class Command(BaseCommand):
    help = "Build the Elimu Library search index from elimu_catalog.json"

    def handle(self, *args, **options):
        if not CATALOG.exists():
            self.stderr.write(self.style.ERROR(
                f"Catalog not found: {CATALOG}\n"
                "Run: python config/crawl_elimu_library.py first."
            ))
            return

        raw = json.loads(CATALOG.read_text(encoding="utf-8"))
        self.stdout.write(f"Loaded {len(raw)} documents from catalog.")

        # Build a multi-key lookup index
        index = {
            "by_grade_subject": {},   # "grade2|mathematics" -> [list of docs]
            "by_grade":         {},   # "grade2" -> [list of docs]
            "by_subject":       {},   # "mathematics" -> [list of docs]
            "by_category":      {},   # "primary exams" -> [list]
            "all":              [],
        }

        for doc in raw:
            # Normalise keys
            grade   = (doc.get("grade")   or "").lower().replace(" ", "")
            subject = (doc.get("subject") or "").lower().replace(" ", "")
            cat     = (doc.get("category") or "").lower()
            term    = doc.get("term")
            year    = doc.get("year")

            entry = {
                "title":    doc.get("title", ""),
                "url":      doc.get("url", ""),
                "grade":    doc.get("grade"),
                "subject":  doc.get("subject"),
                "category": doc.get("category"),
                "term":     term,
                "year":     year,
                "price":    doc.get("price"),
            }

            # by_grade_subject
            if grade and subject:
                key = f"{grade}|{subject}"
                index["by_grade_subject"].setdefault(key, []).append(entry)

            # by_grade
            if grade:
                index["by_grade"].setdefault(grade, []).append(entry)

            # by_subject
            if subject:
                index["by_subject"].setdefault(subject, []).append(entry)

            # by_category
            if cat:
                index["by_category"].setdefault(cat, []).append(entry)

            index["all"].append(entry)

        INDEX_OUT.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(
            f"Index saved: {INDEX_OUT}\n"
            f"  {len(index['by_grade_subject'])} grade+subject combos\n"
            f"  {len(index['by_grade'])} grades\n"
            f"  {len(index['by_subject'])} subjects\n"
            f"  {len(index['all'])} total documents"
        ))
