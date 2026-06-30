# elimu_ai/catalog_search.py
# Fast search over the locally stored Elimu Library catalog index.
# Built by: python config/crawl_elimu_library.py + python manage.py index_elimu_catalog

import json, re, pathlib, sys

_INDEX_PATH   = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_index.json")
_CATALOG_PATH = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_catalog.json")
_index   = None
_catalog = None

MPESA_TILL  = "323253"
PAY_URL     = "https://www.elimulibrary.com/pay/"
BASE_SEARCH = "https://www.elimulibrary.com/?s="

# Default prices by category type
_PRICE_MAP = {
    "notes": "KES 199-399",
    "schemes": "KES 199",
    "lesson plan": "KES 199",
    "booklet": "KES 349",
    "homework": "KES 349",
    "designs": "KES 199",
}
_DEFAULT_PRICE = "KES 100"

# Subject aliases — maps user-friendly names to catalog-stored names
_SUBJECT_ALIASES = {
    "maths":              "mathematics",
    "math":               "mathematics",
    "eng":                "english",
    "kisw":               "kiswahili",
    "swahili":            "kiswahili",
    "bio":                "biology",
    "chem":               "chemistry",
    "phys":               "physics",
    "hist":               "history",
    "geo":                "geography",
    "geog":               "geography",
    "bus":                "businessstudies",
    "business":           "businessstudies",
    "comp":               "computerstudies",
    "pre tech":           "pre-technicalstudies",
    "pre-tech":           "pre-technicalstudies",
    "agri":               "agricultureandnutrition",
    "agriculture":        "agricultureandnutrition",
    "social":             "socialstudies",
    "integ":              "integratedscience",
    "integrated":         "integratedscience",
    "environ":            "environmentalactivities",
    "creative":           "creativearts",
    "mathactivities":     "mathematicsactivities",
    "engactivities":      "englishactivities",
    "kiswactivities":     "kiswahiliactivities",
}

def _resolve_subject(s):
    """Normalise a subject string to match catalog keys."""
    if not s:
        return s
    n = _norm(s)
    return _SUBJECT_ALIASES.get(n, n)



def _load():
    global _index, _catalog
    if _index is None and _INDEX_PATH.exists():
        _index = json.loads(_INDEX_PATH.read_text(encoding="utf-8"))
    if _catalog is None and _CATALOG_PATH.exists():
        _catalog = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))


def _norm(s):
    return (s or "").lower().replace(" ", "")


def _price(doc):
    if doc.get("price"):
        return doc["price"]
    cat = (doc.get("category") or "").lower()
    for k, v in _PRICE_MAP.items():
        if k in cat:
            return v
    return _DEFAULT_PRICE


def _score(doc, grade=None, subject=None, term=None, year=None):
    score = 0
    if grade   and _norm(doc.get("grade"))   == _norm(grade):   score += 4
    if subject and _norm(doc.get("subject")) == _norm(subject): score += 4
    if term    and str(doc.get("term"))      == str(term):      score += 2
    if year    and str(doc.get("year"))      == str(year):      score += 2
    return score


def _extract_from_keyword(keyword):
    """Pull grade and subject out of a free-text keyword string."""
    kw = keyword.lower()
    grade = None; subject = None; term = None; year = None

    m = re.search(r"grade\s*(\d+|pp1|pp2)", kw)
    if m:
        grade = f"grade{m.group(1)}"
    m = re.search(r"form\s*(\d)", kw)
    if m and not grade:
        grade = f"form{m.group(1)}"
    m = re.search(r"term\s*(\d)", kw)
    if m:
        term = m.group(1)
    m = re.search(r"\b(20\d{2})\b", kw)
    if m:
        year = m.group(1)

    subjects = [
        "social studies", "integrated science", "environmental activities",
        "creative arts", "pre-technical studies", "agriculture and nutrition",
        "mathematics activities", "mathematics", "english activities", "english",
        "kiswahili activities", "kiswahili", "biology", "chemistry", "physics",
        "history", "geography", "cre", "ire", "business studies",
        "computer studies", "agriculture", "science",
    ]
    for s in subjects:
        if s in kw:
            subject = s.replace(" ", "")
            break

    return grade, subject, term, year


def search_catalog(grade=None, subject=None, term=None, year=None,
                   keyword=None, max_results=5):
    """
    Search the Elimu Library catalog index.
    Returns list of dicts: {title, url, grade, subject, term, year, price, category}
    """
    _load()
    candidates = []

    # Normalise incoming grade/subject
    g = _norm(grade)
    s = _resolve_subject(subject)

    if _index:
        # 1. Exact grade + subject
        if g and s:
            candidates = list(_index.get("by_grade_subject", {}).get(f"{g}|{s}", []))

        # 2. Subject only FIRST — prevents wrong-subject results from grade fallback
        #    e.g. 'biology grade 3' — grade 3 has no biology, should show biology docs from any grade
        if not candidates and s:
            candidates = list(_index.get("by_subject", {}).get(s, []))
            if not candidates:
                s_raw = _norm(subject) if subject else s
                candidates = list(_index.get("by_subject", {}).get(s_raw, []))
            # If we also have a grade, prefer docs matching that grade
            if candidates and g:
                grade_filtered = [d for d in candidates if _norm(d.get("grade", "")) == g]
                if grade_filtered:
                    candidates = grade_filtered
                # else: keep all-grade subject results — better than wrong subject

        # 3. Grade only — last resort (most likely returns mixed subjects)
        if not candidates and g:
            candidates = list(_index.get("by_grade", {}).get(g, []))

        # 4. Keyword: title text search
        if not candidates and keyword:
            kw = keyword.lower()
            candidates = [d for d in _index.get("all", [])
                          if kw in (d.get("title") or "").lower()]

        # 5. Extract grade/subject from keyword and retry index
        if not candidates and keyword:
            kg, ks, kt, ky = _extract_from_keyword(keyword)
            if kg and ks:
                candidates = _index.get("by_grade_subject", {}).get(f"{kg}|{ks}", [])
            elif kg:
                candidates = _index.get("by_grade", {}).get(kg, [])
            elif ks:
                candidates = _index.get("by_subject", {}).get(ks, [])
            # Merge term/year from keyword if not already set
            if kt and not term: term = kt
            if ky and not year: year = ky

    elif _catalog:
        kw = (keyword or "").lower()
        candidates = [d for d in _catalog
                      if not kw or kw in (d.get("title") or "").lower()]

    # Apply keyword filter if we have both candidates and keyword
    if candidates and keyword:
        kw = keyword.lower()
        # Try filtered; keep original if filter kills everything
        filtered = [d for d in candidates
                    if any(w in (d.get("title") or "").lower()
                           for w in kw.split() if len(w) > 3)]
        if filtered:
            candidates = filtered

    # Score, deduplicate, return top N
    scored = sorted(candidates, key=lambda d: _score(d, grade, subject, term, year), reverse=True)
    seen = set()
    results = []
    for d in scored:
        url = d.get("url", "")
        if url and url not in seen:
            seen.add(url)
            results.append(d)
        if len(results) >= max_results:
            break

    return results


def format_recommendations(results, question=""):
    """
    Format results as plain text ready for the chat widget.
    Each document URL is on its own line so linkify() converts it
    to a clickable anchor pointing directly to the document page.
    """
    from urllib.parse import quote
    lines = []

    if not results:
        lines.append("I didn't find an exact match in the catalog. You can search directly here:")
        lines.append(f"{BASE_SEARCH}{quote(question)}")
    else:
        lines.append("Here are the exact materials from the Elimu Library:")
        lines.append("")
        for i, doc in enumerate(results, 1):
            title  = doc.get("title", "Document").title()
            url    = doc.get("url", "")
            price  = _price(doc)
            term   = f"Term {doc['term']}" if doc.get("term") else ""
            year   = doc.get("year", "")
            grade  = doc.get("grade", "")
            subj   = doc.get("subject", "")
            cat    = doc.get("category", "")

            desc_parts = [p for p in [year, grade, subj, term] if p]
            desc = "  " + " | ".join(desc_parts) if desc_parts else ""

            # Title line
            lines.append(f"{i}. {title}")
            if desc:
                lines.append(desc)
            lines.append(f"  Category: {cat}")
            lines.append(f"  Price: {price}")
            # URL on its own line — linkify() in the widget will make it clickable
            lines.append(f"  {url}")
            lines.append("")

    lines.append(f"All documents are paid via M-Pesa Till {MPESA_TILL}.")
    lines.append(f"Pay online at: {PAY_URL}")
    return "\n".join(lines)


def catalog_available():
    """True if catalog or index has been built."""
    return _INDEX_PATH.exists() or _CATALOG_PATH.exists()
