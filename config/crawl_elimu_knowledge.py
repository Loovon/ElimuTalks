"""
Crawl the Elimu Library Knowledge Hub (https://www.elimulibrary.com/knowledge)

Extracts every piece of content from every knowledge article:
  - title, slug, url, description
  - full article body text (paragraphs, headings, lists)
  - FAQ questions and answers
  - author name, job title, date modified
  - grade, subject, curriculum, doc_type (parsed from slug + content)
  - linked document URLs (download links pointing back to /site/document/)
  - structured text ready for embedding into a vector database

Output: C:/Users/Lootus/MyAgent/elimu_knowledge.json

After crawling run the ingestion script:
  python config/ingest_knowledge_qdrant.py   (Qdrant cloud)
  OR
  python config/ingest_knowledge_chroma.py   (local ChromaDB)

Run:  python config/crawl_elimu_knowledge.py
"""

import urllib.request
import time
import json
import re
import pathlib
from html.parser import HTMLParser

OUTPUT = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_knowledge.json")
BASE   = "https://www.elimulibrary.com"
INDEX  = "https://www.elimulibrary.com/knowledge"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
}


# ─── HTTP helper ─────────────────────────────────────────────────────────────

def fetch(url: str, retries: int = 3, delay: float = 1.5) -> str:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as exc:
            if attempt < retries - 1:
                time.sleep(delay * (attempt + 1))
            else:
                print(f"  FAIL: {url} — {exc}")
                return ""


# ─── Index parser — collect all /knowledge/ links ───────────────────────────

def get_knowledge_links(html: str) -> list:
    """Return all unique /knowledge/<slug> links from the index page."""
    pattern = re.compile(
        r'href="(https://www\.elimulibrary\.com/knowledge/[^"#?]+)"',
        re.IGNORECASE
    )
    seen = set()
    links = []
    for m in pattern.finditer(html):
        url = m.group(1).rstrip("/")
        if url != INDEX and url not in seen:
            seen.add(url)
            links.append(url)
    return links


# ─── Article content parser ──────────────────────────────────────────────────

class ArticleParser(HTMLParser):
    """
    Extract all meaningful content from a knowledge article page.
    Captures: headings, paragraphs, lists, FAQ sections.
    """

    def reset(self):
        """Override reset() so all state is set BEFORE feed() is called."""
        super().reset()
        self.in_article    = False
        self._in_skip      = False   # inside script/style/header/footer/nav
        self._tag_stack    = []
        self.sections      = []
        self._cur_section  = {"heading": "", "paragraphs": [], "items": []}
        self._capture      = False
        self._buf          = []
        self._in_li        = False
        self._in_h         = False
        self._h_level      = 0
        self.doc_links     = []

    def __init__(self):
        # reset() is called by super().__init__() — our override above runs first
        super().__init__()

    def handle_starttag(self, tag, attrs):
        attrs_d = dict(attrs)
        self._tag_stack.append(tag)

        # Skip nav, script, style, header, footer
        if tag in ("script", "style", "header", "footer", "nav"):
            self._in_skip = True

        # Article body
        cls = attrs_d.get("class", "")
        if tag == "article" and ("hub-body" in cls or "article" in cls.lower()):
            self.in_article = True

        # Collect /site/document/ links
        href = attrs_d.get("href", "")
        if "/site/document/" in href:
            url = href if href.startswith("http") else BASE + href
            if url not in self.doc_links:
                self.doc_links.append(url)

        if not self.in_article or self._in_skip:
            return

        # Headings
        if tag in ("h1", "h2", "h3", "h4"):
            # Save previous section
            if self._cur_section["heading"] or self._cur_section["paragraphs"]:
                self.sections.append(dict(self._cur_section))
            self._cur_section = {"heading": "", "paragraphs": [], "items": []}
            self._in_h = True
            self._h_level = int(tag[1])
            self._buf = []

        if tag == "p":
            self._capture = True
            self._buf = []

        if tag == "li":
            self._in_li = True
            self._buf = []

    def handle_endtag(self, tag):
        if self._tag_stack and self._tag_stack[-1] == tag:
            self._tag_stack.pop()

        if tag in ("script", "style", "header", "footer", "nav"):
            self._in_skip = False

        if not self.in_article or self._in_skip:
            return

        if tag in ("h1", "h2", "h3", "h4") and self._in_h:
            self._cur_section["heading"] = " ".join(self._buf).strip()
            self._in_h = False
            self._buf = []

        if tag == "p" and self._capture:
            text = " ".join(self._buf).strip()
            if text and len(text) > 10:
                self._cur_section["paragraphs"].append(text)
            self._capture = False
            self._buf = []

        if tag == "li" and self._in_li:
            text = " ".join(self._buf).strip()
            if text and len(text) > 3:
                self._cur_section["items"].append(text)
            self._in_li = False
            self._buf = []

        if tag == "article":
            self.in_article = False
            if self._cur_section["heading"] or self._cur_section["paragraphs"]:
                self.sections.append(dict(self._cur_section))

    def handle_data(self, data):
        if self._in_skip:
            return
        text = data.strip()
        if not text:
            return
        if self.in_article and (self._capture or self._in_li or self._in_h):
            self._buf.append(text)


def extract_json_ld(html: str) -> dict:
    """Extract Article JSON-LD metadata."""
    blocks = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>',
        html,
        re.DOTALL
    )
    for block in blocks:
        try:
            data = json.loads(block)
            if data.get("@type") == "Article":
                return data
        except Exception:
            pass
    return {}


def extract_meta(html: str) -> dict:
    """Extract <meta> description and title."""
    title_m = re.search(r"<title>([^<]+)</title>", html, re.I)
    desc_m  = re.search(r'<meta name="description" content="([^"]+)"', html, re.I)
    return {
        "title":       title_m.group(1).strip() if title_m else "",
        "description": desc_m.group(1).strip()  if desc_m  else "",
    }


# ─── Metadata inference from slug + content ──────────────────────────────────

def infer_meta(slug: str, title: str, text: str) -> dict:
    """Parse grade, subject, curriculum, doc_type from slug and title."""
    combined = (slug + " " + title).upper()

    # Grade
    grade = None
    m = re.search(r"GRADE[_\- ]*(\d+|PP1|PP2)", combined)
    if m:
        grade = "Grade " + m.group(1).replace("_", "").replace("-", "").upper()
    else:
        m = re.search(r"FORM[_\- ]*(\d)", combined)
        if m:
            grade = "Form " + m.group(1)

    # Subject
    subject = None
    subjects = [
        "INTEGRATED SCIENCE", "SOCIAL STUDIES", "ENVIRONMENTAL ACTIVITIES",
        "CREATIVE ARTS", "PRE-TECHNICAL STUDIES", "AGRICULTURE AND NUTRITION",
        "AGRICULTURE", "MATHEMATICS ACTIVITIES", "MATHEMATICS",
        "ENGLISH ACTIVITIES", "ENGLISH", "KISWAHILI ACTIVITIES", "KISWAHILI",
        "BIOLOGY", "CHEMISTRY", "PHYSICS", "HISTORY AND GOVERNMENT", "HISTORY",
        "GEOGRAPHY", "CRE", "IRE", "BUSINESS STUDIES", "COMPUTER STUDIES",
        "MUSIC", "FRENCH", "MANDARIN", "LIFE SKILLS",
    ]
    slug_upper = slug.upper().replace("-", " ")
    for s in subjects:
        if s in slug_upper or s in combined:
            subject = s.title()
            break

    # Doc type
    doc_type = None
    if "CURRICULUM-DESIGN" in slug or "CURRICULUM DESIGN" in combined:
        doc_type = "Curriculum Design"
    elif "SCHEMES-OF-WORK" in slug or "SCHEMES OF WORK" in combined:
        doc_type = "Schemes of Work"
    elif "LESSON-PLAN" in slug or "LESSON PLAN" in combined:
        doc_type = "Lesson Plan"
    elif "NOTES" in slug.upper() or "NOTES" in combined:
        doc_type = "Notes"
    elif "ASSESSMENT" in combined or "EXAM" in combined:
        doc_type = "Assessment"

    # Curriculum
    curriculum = None
    if "CBC" in combined or "COMPETENCY" in combined:
        curriculum = "CBC"
    elif "8-4-4" in combined:
        curriculum = "8-4-4"

    return {
        "grade":      grade,
        "subject":    subject,
        "doc_type":   doc_type,
        "curriculum": curriculum,
    }


# ─── Build full text for embedding ──────────────────────────────────────────

def build_embedding_text(article: dict) -> str:
    """
    Build a rich text string optimised for semantic search embedding.
    Includes all metadata + full article content.
    """
    parts = []

    if article.get("title"):
        parts.append("Title: " + article["title"])

    if article.get("description"):
        parts.append("Description: " + article["description"])

    # Structured fields
    fields = [
        ("Grade",      article.get("grade")),
        ("Subject",    article.get("subject")),
        ("Type",       article.get("doc_type")),
        ("Curriculum", article.get("curriculum")),
        ("Author",     article.get("author_name")),
    ]
    field_lines = [f"{k}: {v}" for k, v in fields if v]
    if field_lines:
        parts.append("\n".join(field_lines))

    # Full article sections
    for section in article.get("sections", []):
        if section.get("heading"):
            parts.append("\n" + section["heading"])
        for p in section.get("paragraphs", []):
            parts.append(p)
        for item in section.get("items", []):
            parts.append("- " + item)

    # FAQ
    for faq in article.get("faqs", []):
        parts.append(f"Q: {faq['question']}")
        parts.append(f"A: {faq['answer']}")

    return "\n\n".join(parts)


def extract_faqs(sections: list) -> list:
    """Extract FAQ Q&A pairs from sections."""
    faqs = []
    in_faq = False
    current_q = None
    current_a = []

    for section in sections:
        heading = section.get("heading", "").lower()
        if "faq" in heading or "frequently asked" in heading or "questions" in heading:
            in_faq = True

        if in_faq:
            for para in section.get("paragraphs", []):
                if para.startswith("Q:") or (para.endswith("?") and len(para) < 200):
                    if current_q and current_a:
                        faqs.append({"question": current_q, "answer": " ".join(current_a)})
                    current_q = para.lstrip("Q:").strip()
                    current_a = []
                elif current_q:
                    current_a.append(para)
            for item in section.get("items", []):
                if item.endswith("?") and len(item) < 200:
                    if current_q and current_a:
                        faqs.append({"question": current_q, "answer": " ".join(current_a)})
                    current_q = item
                    current_a = []

    if current_q and current_a:
        faqs.append({"question": current_q, "answer": " ".join(current_a)})

    return faqs


# ─── Parse one article page ──────────────────────────────────────────────────

def parse_article(url: str, html: str) -> dict:
    slug = url.replace(INDEX, "").replace(BASE + "/knowledge/", "").strip("/")

    # JSON-LD metadata
    ld     = extract_json_ld(html)
    meta   = extract_meta(html)

    title       = ld.get("headline") or meta["title"]
    description = ld.get("description") or meta["description"]
    author      = ld.get("author", {})
    author_name = author.get("name", "") if isinstance(author, dict) else ""
    author_job  = author.get("jobTitle", "") if isinstance(author, dict) else ""
    date_mod    = ld.get("dateModified", "")

    # Full content
    parser = ArticleParser()
    parser.feed(html)
    sections = parser.sections
    doc_links = parser.doc_links

    faqs = extract_faqs(sections)

    # Infer structured metadata
    full_text = " ".join(
        " ".join(s.get("paragraphs", [])) for s in sections
    )
    inferred = infer_meta(slug, title, full_text)

    article = {
        "url":          url,
        "slug":         slug,
        "title":        title,
        "description":  description,
        "author_name":  author_name,
        "author_job":   author_job,
        "date_modified": date_mod,
        "grade":        inferred["grade"],
        "subject":      inferred["subject"],
        "doc_type":     inferred["doc_type"],
        "curriculum":   inferred["curriculum"],
        "sections":     sections,
        "faqs":         faqs,
        "doc_links":    doc_links,
    }

    # Build embedding text (stored separately for ingestion)
    article["embedding_text"] = build_embedding_text(article)

    return article


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    print("Fetching Knowledge Hub index...")
    index_html = fetch(INDEX)
    if not index_html:
        print("ERROR: Could not fetch index page")
        return

    links = get_knowledge_links(index_html)
    print(f"Found {len(links)} knowledge articles to crawl")

    # Resume from existing output
    if OUTPUT.exists():
        existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
        existing_urls = {a["url"] for a in existing}
        all_articles = existing
        print(f"Resuming from {len(existing)} existing articles")
    else:
        existing_urls = set()
        all_articles = []

    new_count = 0
    for i, url in enumerate(links, 1):
        if url in existing_urls:
            continue

        print(f"  [{i}/{len(links)}] {url}")
        html = fetch(url)
        if not html:
            continue

        article = parse_article(url, html)

        # Show what we got
        text_len = len(article.get("embedding_text", ""))
        sections = len(article.get("sections", []))
        faqs     = len(article.get("faqs", []))
        docs     = len(article.get("doc_links", []))
        print(f"       title={article['title'][:50]} "
              f"grade={article['grade']} subject={article['subject']} "
              f"sections={sections} faqs={faqs} docs={docs} chars={text_len}")

        all_articles.append(article)
        existing_urls.add(url)
        new_count += 1

        # Write incrementally every 10 articles
        if new_count % 10 == 0:
            OUTPUT.write_text(
                json.dumps(all_articles, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )

        # Polite delay
        time.sleep(0.8)

    # Final save
    OUTPUT.write_text(
        json.dumps(all_articles, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    # Stats
    total    = len(all_articles)
    with_text = sum(1 for a in all_articles if len(a.get("embedding_text","")) > 100)
    with_grade = sum(1 for a in all_articles if a.get("grade"))
    with_faqs  = sum(1 for a in all_articles if a.get("faqs"))
    total_chars = sum(len(a.get("embedding_text","")) for a in all_articles)

    print(f"""
Done!
  Articles crawled:   {total}
  With content:       {with_text}
  With grade parsed:  {with_grade}
  With FAQs:          {with_faqs}
  Total text chars:   {total_chars:,}
  Output:             {OUTPUT}

Next steps:
  python config/ingest_knowledge_chroma.py   # → local ChromaDB (for dev)
  python config/ingest_knowledge_qdrant.py   # → Qdrant cloud (for production)
""")


if __name__ == "__main__":
    main()
