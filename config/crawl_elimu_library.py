"""
Crawl the Elimu Library catalog and build a local JSON index.

Stores: title, url, category, grade, subject, price, doc_id, term, year

Run:  python config/crawl_elimu_library.py
This will create:  C:/Users/Lootus/MyAgent/elimu_catalog.json
"""

import sys, os, time, json, re, pathlib
import urllib.request, urllib.parse
from html.parser import HTMLParser

OUTPUT = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_catalog.json")

BASE = "https://www.elimulibrary.com"

# All known category IDs — ordered by usefulness for student queries first
CATEGORIES = [
    (4,  "exams-and-homework-pri",               "Primary Exams and Assessments"),
    (12, "quizzes",                               "JSS Assessments and Exams"),
    (3,  "exams-and-homework-sec",                "Secondary Exams and Revision"),
    (34, "senior-school-assessments-11-12-25-11-32-26", "Senior School Exams"),
    (6,  "primary-notes",                         "Primary Notes"),
    (30, "jss-notes-topical-booklets",            "JSS Notes"),
    (5,  "secondary-notes",                       "Secondary Notes"),
    (33, "senior-school-notes-16-04-25-11-30-17", "Senior School Notes"),
    (14, "kcse-revision-exams",                   "KCSE Revision Exams"),
    (13, "topical-questions",                     "Topical Question Booklets"),
    (27, "holiday-homework-booklets",             "Homework Booklets"),
    (1,  "schemes-of-work",                       "Schemes of Work"),
    (2,  "lesson-plans",                          "Lesson Plans"),
    (26, "termly-lesson-plans",                   "Termly Lesson Plans"),
    (10, "tests-cbc",                             "Tests CBC"),
    (22, "cbc-assessment-books",                  "CBC Assessment Books"),
    (7,  "cbc-curriculum-designs",               "CBC Curriculum Designs"),
]

# Max pages per category — set to None for full crawl, or a number for quick mode
MAX_PAGES = None   # change to e.g. 5 for a quick test

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
}


def fetch(url: str, retries=3, delay=2) -> str:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(delay * (attempt + 1))
            else:
                print(f"  FETCH FAIL: {url} — {e}")
                return ""


class DocumentParser(HTMLParser):
    """Extract document cards from an Elimu Library category/search page."""
    def __init__(self):
        super().__init__()
        self.docs = []
        self._in_card = False
        self._current = {}
        self._capture_text = False
        self._tag_stack = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        href = attrs.get("href", "")
        # Detect document links
        if tag == "a" and "/site/document/" in href:
            full = href if href.startswith("http") else BASE + href
            self._current = {"url": full}
            self._in_card = True
            self._capture_text = True
        self._tag_stack.append(tag)

    def handle_endtag(self, tag):
        if self._tag_stack:
            self._tag_stack.pop()
        if tag == "a" and self._in_card and self._current.get("url"):
            self._in_card = False
            self._capture_text = False
            if self._current not in self.docs and self._current.get("title"):
                self.docs.append(dict(self._current))

    def handle_data(self, data):
        if self._capture_text and self._in_card:
            t = data.strip()
            if t and len(t) > 3:
                if "title" not in self._current:
                    self._current["title"] = t
                elif "KES" in t:
                    self._current["price"] = t.strip()


def parse_document_meta(title: str, url: str, category_name: str) -> dict:
    """Extract grade, subject, term, year from the document title."""
    doc = {
        "title": title,
        "url": url,
        "category": category_name,
        "grade": None,
        "subject": None,
        "term": None,
        "year": None,
        "price": None,
    }

    t = title.upper()

    # Year
    m = re.search(r'\b(20\d{2})\b', t)
    if m:
        doc["year"] = m.group(1)

    # Grade / Form / PP
    m = re.search(r'GRADE\s*(\d+|PP1|PP2|PRE.?PRIMARY\s*\d*)', t)
    if m:
        doc["grade"] = "Grade " + m.group(1).strip()
    else:
        m = re.search(r'FORM\s*(\d)', t)
        if m:
            doc["grade"] = "Form " + m.group(1)
        else:
            m = re.search(r'PP\s*(\d)', t)
            if m:
                doc["grade"] = "PP" + m.group(1)

    # Term
    m = re.search(r'TERM\s*(\d)', t)
    if m:
        doc["term"] = m.group(1)

    # Subject — ordered longest first to avoid partial matches
    subjects = [
        "INTEGRATED SCIENCE", "SOCIAL STUDIES", "ENVIRONMENTAL ACTIVITIES",
        "CREATIVE ARTS", "PRE-TECHNICAL STUDIES", "AGRICULTURE AND NUTRITION",
        "BUSINESS STUDIES", "COMPUTER STUDIES", "HOME SCIENCE",
        "MATHEMATICS ACTIVITIES", "MATHEMATICS", "ENGLISH ACTIVITIES",
        "ENGLISH", "KISWAHILI ACTIVITIES", "KISWAHILI", "BIOLOGY", "CHEMISTRY",
        "PHYSICS", "HISTORY", "GEOGRAPHY", "CRE", "IRE", "MUSIC",
        "AGRICULTURE", "ART", "SCIENCE",
    ]
    for s in subjects:
        if s in t:
            doc["subject"] = s.title()
            break

    return doc


def crawl_category(cat_id: int, cat_slug: str, cat_name: str) -> list:
    docs = []
    page = 1
    seen_urls = set()
    while True:
        if page == 1:
            url = f"{BASE}/site/category/{cat_id}/{cat_slug}"
        else:
            url = f"{BASE}/site/category/{cat_id}/{cat_slug}?page={page}"

        html = fetch(url)
        if not html:
            break

        parser = DocumentParser()
        parser.feed(html)
        new = [d for d in parser.docs if d.get("url") and d["url"] not in seen_urls]
        if not new:
            break

        for d in new:
            seen_urls.add(d["url"])
            meta = parse_document_meta(d.get("title", ""), d["url"], cat_name)
            if d.get("price"):
                meta["price"] = d["price"]
            docs.append(meta)

        # Check for next page link
        if (f"page={page + 1}" in html or "Next" in html) and (MAX_PAGES is None or page < MAX_PAGES):
            page += 1
            time.sleep(0.8)
        else:
            break
        time.sleep(0.6)

    return docs


def main():
    all_docs = []
    total = 0

    # Load any existing partial catalog
    if OUTPUT.exists():
        existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
        existing_urls = {d["url"] for d in existing}
        all_docs = existing
        total = len(existing)
        print(f"Resuming from {total} existing documents.")
    else:
        existing_urls = set()

    for cat_id, cat_slug, cat_name in CATEGORIES:
        print(f"Crawling: {cat_name} (category {cat_id})...")
        docs = crawl_category(cat_id, cat_slug, cat_name)
        new_docs = [d for d in docs if d["url"] not in existing_urls]
        all_docs.extend(new_docs)
        for d in new_docs:
            existing_urls.add(d["url"])
        total = len(all_docs)
        print(f"  Found {len(docs)} docs, {len(new_docs)} new ({total} total)")

        # Write incrementally after each category
        OUTPUT.write_text(json.dumps(all_docs, indent=2, ensure_ascii=False), encoding="utf-8")
        time.sleep(1.5)  # polite delay between categories

    print(f"\nDone. Saved {total} unique documents to {OUTPUT}")
    print("Run: python manage.py index_elimu_catalog")


if __name__ == "__main__":
    main()
