from django import template
from django.utils.safestring import mark_safe
import re

register = template.Library()

# ── Keyword → URL linker ──────────────────────────────────────────────────────
MAP = {
    r'KCSE':     'https://elimulibrary.example.org/kcse',
    r'CBC':      'https://elimulibrary.example.org/cbc',
    r'Revision': 'https://elimulibrary.example.org/revision',
}

COMPILED_MAP = {
    re.compile(r"\b(" + kw + r")\b", flags=re.IGNORECASE): url
    for kw, url in MAP.items()
}


@register.filter
def link_elimu(value):
    text = str(value)
    for pattern, url in COMPILED_MAP.items():
        text = pattern.sub(r'<a href="' + url + r'">\1</a>', text)
    return mark_safe(text)


# ── Category icon/description helpers ────────────────────────────────────────
CATEGORY_META = {
    'kcse':     {'icon': '📘', 'desc': 'Past papers, notes and subject mastery for national exams.'},
    'cbc':      {'icon': '🎯', 'desc': 'Competency-based learning support for parents and teachers.'},
    'revision': {'icon': '📝', 'desc': 'Exam strategies, schedules and past-paper walkthroughs.'},
    'teachers': {'icon': '🧑‍🏫', 'desc': 'Pedagogy, classroom resources and CPD conversations.'},
    'parents':  {'icon': '👨‍👩‍👧', 'desc': 'Family engagement, homework help and parental guidance.'},
}


@register.filter
def category_icon(slug):
    """Return the emoji icon for a category slug."""
    return CATEGORY_META.get(slug.lower(), {}).get('icon', '💬')


@register.filter
def category_desc(slug):
    """Return a short description for a category slug."""
    return CATEGORY_META.get(slug.lower(), {}).get('desc', 'Focused academic discussions.')
