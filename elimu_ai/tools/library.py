# elimu_ai/tools/library.py
# Librarian persona: pure catalog lookup — ZERO Ollama dependency.
# Returns exact /site/document/ URLs from the crawled catalog.

import re
from urllib.parse import quote

from elimu_ai.catalog_search import (
    search_catalog,
    format_recommendations,
    catalog_available,
)

from elimu_ai.tools.teacher import (
    extract_context,
    needs_clarification,
)

MPESA_TILL  = "323253"
PAY_URL     = "https://www.elimulibrary.com/pay/"
BASE_SEARCH = "https://www.elimulibrary.com/?s="

CATEGORY_URLS = {
    "primary_exams":   "https://www.elimulibrary.com/site/category/4/exams-and-homework-pri",
    "jss_exams":       "https://www.elimulibrary.com/site/category/12/quizzes",
    "senior_exams":    "https://www.elimulibrary.com/site/category/34/senior-school-assessments-11-12-25-11-32-26",
    "secondary_exams": "https://www.elimulibrary.com/site/category/3/exams-and-homework-sec",
    "primary_notes":   "https://www.elimulibrary.com/site/category/6/primary-notes",
    "jss_notes":       "https://www.elimulibrary.com/site/category/30/jss-notes-topical-booklets",
    "senior_notes":    "https://www.elimulibrary.com/site/category/33/senior-school-notes-16-04-25-11-30-17",
    "secondary_notes": "https://www.elimulibrary.com/site/category/5/secondary-notes",
    "schemes":         "https://www.elimulibrary.com/site/category/1/schemes-of-work",
    "lesson_plans":    "https://www.elimulibrary.com/site/category/2/lesson-plans",
    "termly_plans":    "https://www.elimulibrary.com/site/category/26/termly-lesson-plans",
    "kcse_revision":   "https://www.elimulibrary.com/site/category/14/kcse-revision-exams",
    "topical_qs":      "https://www.elimulibrary.com/site/category/13/topical-questions",
    "homework":        "https://www.elimulibrary.com/site/category/27/holiday-homework-booklets",
}


def _infer_doc_type(text):
    """
    Infer what type of document the user wants from their query.
    Returns one of: notes, exam, scheme, lesson_plan, past_paper, revision, homework
    """
    t = text.lower()
    if any(k in t for k in ["scheme", "schemes of work", "sow"]):
        return "scheme"
    if any(k in t for k in ["lesson plan", "lesson plans"]):
        return "lesson_plan"
    if any(k in t for k in ["past paper", "past papers", "knec"]):
        return "past_paper"
    if any(k in t for k in ["notes", "note", "revision notes", "study notes"]):
        return "notes"
    if any(k in t for k in ["homework", "holiday homework"]):
        return "homework"
    if any(k in t for k in ["revision", "topical", "booklet"]):
        return "revision"
    if any(k in t for k in ["exam", "assessment", "test", "quiz", "mid term", "end term", "opener"]):
        return "exam"
    return "exam"  # default — most common request


def _infer_user_role(text):
    """Detect if the user is a teacher (wants schemes/lesson plans) vs student/parent."""
    t = text.lower()
    teacher_kws = ["scheme", "lesson plan", "record of work", "cbc design",
                   "termly plan", "i teach", "my class", "my learners",
                   "classroom", "assessment rubric"]
    return "teacher" if any(k in t for k in teacher_kws) else "student"

def recommend_materials(question, forum_category=None):
    """
    Main librarian entry point. Pure catalog lookup — no LLM.
    Always returns exact /site/document/ links.
    """
    

    ctx = extract_context([{"content": question}])

    # Smart doc-type inference
    doc_type = _infer_doc_type(question)
    # Resolve subject aliases (maths -> mathematics, bio -> biology, etc.)
    if ctx.get("subject"):
        try:
            from elimu_ai.catalog_search import _resolve_subject
            resolved = _resolve_subject(ctx["subject"])
            if resolved:
                ctx["subject"] = resolved.title()
        except Exception:
            pass

    user_role = _infer_user_role(question)

    # Override doc_type for teachers
    if user_role == "teacher" and doc_type == "exam":
        doc_type = "scheme"

    # Inject forum category context
    if forum_category:
        fc = forum_category.lower()
        if "teacher" in fc and doc_type == "exam":
            doc_type = "scheme"
        if "kcse" in fc or "secondary" in fc:
            if not ctx.get("grade"):
                ctx["grade"] = "Form 4"

    # Ask for clarification only if truly nothing to search on
    if not ctx.get("grade") and not ctx.get("subject"):
        clarify = needs_clarification(ctx, question)
        if clarify:
            return clarify

    # Build multiple targeted searches based on doc_type
    search_variants = []
    base_kw = question

    if ctx.get('subject'):  # search even without grade
        g = ctx["grade"]
        s = ctx["subject"]
        yr = ctx.get("year") or "2026"
        tm = ctx.get("term")

        if doc_type == "scheme":
            search_variants = [
                {"grade": g, "subject": s, "term": tm, "year": yr, "keyword": "schemes of work"},
                {"grade": g, "subject": s, "keyword": "schemes"},
            ]
        elif doc_type == "lesson_plan":
            search_variants = [
                {"grade": g, "subject": s, "term": tm, "year": yr, "keyword": "lesson plans"},
                {"grade": g, "subject": s, "keyword": "lesson plan"},
            ]
        elif doc_type == "notes":
            search_variants = [
                {"grade": g, "subject": s, "keyword": "notes"},
                {"grade": g, "subject": s, "year": yr, "keyword": "notes"},
            ]
        elif doc_type == "past_paper":
            search_variants = [
                {"grade": g, "subject": s, "keyword": "past paper"},
                {"grade": g, "subject": s, "keyword": "end term"},
            ]
        elif doc_type == "revision":
            search_variants = [
                {"grade": g, "subject": s, "keyword": "revision"},
                {"grade": g, "subject": s, "keyword": "topical"},
            ]
        elif doc_type == "homework":
            search_variants = [
                {"grade": g, "subject": s, "keyword": "homework"},
                {"grade": g, "keyword": "holiday homework"},
            ]
        else:  # exam / assessment
            search_variants = [
                {"grade": g, "subject": s, "term": tm, "year": yr},
                {"grade": g, "subject": s, "keyword": "assessment"},
                {"grade": g, "subject": s, "keyword": "exam"},
            ]

    if not catalog_available():
        return _fallback_links(ctx, doc_type, question)

    # Try each variant, collect results
    all_results = []
    seen_urls = set()

    for kwargs in (search_variants or [{"keyword": base_kw}]):
        kwargs["max_results"] = 5
        try:
            results = search_catalog(**kwargs)
            for r in results:
                url = r.get("url", "")
                if url and "/site/document/" in url and url not in seen_urls:
                    seen_urls.add(url)
                    all_results.append(r)
        except Exception:
            pass

    # Fallback: keyword only
    if not all_results:
        try:
            results = search_catalog(keyword=question, max_results=5)
            for r in results:
                url = r.get("url", "")
                if url and "/site/document/" in url and url not in seen_urls:
                    seen_urls.add(url)
                    all_results.append(r)
        except Exception:
            pass

    if all_results:
        return format_recommendations(all_results[:5], question)

    return _fallback_links(ctx, doc_type, question)


def _fallback_links(ctx, doc_type, question):
    """Last resort: category browse page + search link."""
    lines = [
        "I couldn't find an exact match right now, but here are the best places to look:",
        "",
    ]

    grade_num = None
    if ctx.get("grade"):
        m = re.search(r"\d+", ctx["grade"])
        if m:
            grade_num = int(m.group())

    # Pick the most relevant category page
    if grade_num is not None:
        if grade_num <= 6:
            cat = "primary_notes" if doc_type == "notes" else "primary_exams"
        elif grade_num <= 9:
            cat = "jss_notes" if doc_type == "notes" else "jss_exams"
        elif grade_num == 10:
            cat = "senior_notes" if doc_type == "notes" else "senior_exams"
        else:
            cat = "secondary_notes" if doc_type == "notes" else "secondary_exams"

        if doc_type in ("scheme", "lesson_plan"):
            cat = "schemes"

        lines.append("Browse here: " + CATEGORY_URLS[cat])

    if doc_type in ("scheme", "lesson_plan"):
        lines.append("Schemes of Work: " + CATEGORY_URLS["schemes"])
        lines.append("Lesson Plans: " + CATEGORY_URLS["lesson_plans"])

    # Build targeted search URL
    parts = [p for p in [
        ctx.get("year", "2026"), ctx.get("grade", ""), ctx.get("subject", ""),
        doc_type if doc_type != "exam" else ""
    ] if p]
    search_q = " ".join(parts).strip() or question
    lines.append("")
    lines.append("Search: " + BASE_SEARCH + quote(search_q))
    lines.append("")
    lines.append("Pay via M-Pesa Till " + MPESA_TILL + ": " + PAY_URL)
    return "\n".join(lines)
