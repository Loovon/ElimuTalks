from django import template
from django.utils.safestring import mark_safe
from django.utils.html import escape
import re

register = template.Library()

# ── Shared markdown stripper ──────────────────────────────────────────────────
def strip_markdown(text: str) -> str:
    """
    Remove all markdown formatting from text so AI-generated content
    reads as plain human-typed prose.
    Handles: ## headers, **bold**, _italic_, backticks, bullets, LaTeX math.
    """
    if not text:
        return text
    # ATX headers: ## Heading → Heading
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    # Setext underlines
    text = re.sub(r'^[=\-]{3,}\s*$', '', text, flags=re.MULTILINE)
    # Bold/italic: **text**, __text__, *text*, _text_
    text = re.sub(r'\*{2,3}([^*\n]+)\*{2,3}', r'\1', text)
    text = re.sub(r'_{2,3}([^_\n]+)_{2,3}', r'\1', text)
    text = re.sub(r'\*([^*\n]+)\*', r'\1', text)
    text = re.sub(r'_([^_\n]+)_', r'\1', text)
    # Code fences and inline code
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # Bullet points: "- item" or "* item"
    text = re.sub(r'^\s*[-*]\s+', '', text, flags=re.MULTILINE)
    # Blockquotes
    text = re.sub(r'^\s*>\s?', '', text, flags=re.MULTILINE)
    # LaTeX inline math: \( ... \)  and  \[ ... \]
    text = re.sub(r'\\\(.*?\\\)', '', text, flags=re.DOTALL)
    text = re.sub(r'\\\[.*?\\\]', '', text, flags=re.DOTALL)
    # Escaped markdown chars: \* \_ \# etc.
    text = re.sub(r'\\([\\`*_{}\[\]()#+\-.!])', r'\1', text)
    # Horizontal rules
    text = re.sub(r'^[-*_]{3,}\s*$', '', text, flags=re.MULTILINE)
    # Collapse excessive blank lines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


# Matches all elimulibrary.com URLs including ?s= search, /site/category/, /site/document/, /pay/
_ELIMU_URL = re.compile(
    r'(https?://(?:www\.)?elimulibrary\.com[A-Za-z0-9\-._~:/?#\[\]@!$&\'()*+,;=%]*)',
    re.IGNORECASE
)

def _link_label(url):
    if '/pay/' in url:
        return '💳 Pay via M-Pesa to unlock'
    if '/site/document/' in url:
        return '📄 View document on Elimu Library'
    if '/site/category/' in url:
        return '📂 Browse on Elimu Library'
    if '?s=' in url or '/?s' in url:
        return '🔍 Search Elimu Library'
    return '📚 Open Elimu Library'

def _linkify_elimu(text: str) -> str:
    """Replace all elimulibrary.com URLs with styled clickable anchor tags."""
    def replace(m):
        raw = m.group(1).rstrip('.,;:!?)\'\"')
        label = _link_label(raw)
        return (
            f'<a href="{raw}" target="_blank" rel="noopener noreferrer" '
            f'class="elimu-link">{label}</a>'
        )
    return _ELIMU_URL.sub(replace, text)


@register.filter(is_safe=True, needs_autoescape=True)
def render_post(value, autoescape=True):
    """
    Render forum post / article content safely:
    1. Strip idempotency prefix [idem:xxx] stored by the AI API
    2. Strip any markdown (##, **, __, backticks, LaTeX)
    3. Escape HTML
    4. Convert newlines to <br>
    5. Make elimulibrary.com URLs clickable anchors
    """
    text = str(value)
    # Strip idempotency marker added by /api/ai/forum/answers/
    # Format: [idem:hexdigest]\ncontent
    if text.startswith('[idem:') and ']\n' in text[:40]:
        text = text[text.index(']\n') + 2:]
    # Strip markdown
    text = strip_markdown(text)
    # Escape HTML entities
    if autoescape:
        text = escape(text)
    # Newlines → line breaks
    text = text.replace('\n', '<br>')
    # Linkify Elimu Library URLs
    text = _linkify_elimu(text)
    return mark_safe(text)


# ── Legacy link_elimu filter (keep for backward compat) ──────────────────────
MAP = {
    r'KCSE':     'https://www.elimulibrary.com/?s=KCSE',
    r'CBC':      'https://www.elimulibrary.com/?s=CBC',
    r'Revision': 'https://www.elimulibrary.com/?s=Revision',
}
COMPILED_MAP = {
    re.compile(r'\b(' + kw + r')\b', flags=re.IGNORECASE): url
    for kw, url in MAP.items()
}

@register.filter
def link_elimu(value):
    text = str(value)
    for pattern, url in COMPILED_MAP.items():
        text = pattern.sub(
            r'<a href="' + url + r'" target="_blank" rel="noopener">\1</a>',
            text
        )
    return mark_safe(text)


@register.filter(name='display_name')
def display_name(value):
    if value is None:
        return 'Unknown'

    if hasattr(value, 'get_full_name'):
        full_name = value.get_full_name().strip()
        if full_name:
            return full_name

    username = getattr(value, 'username', str(value))
    if not username:
        return 'Unknown'

    if username == 'elimu_ai_worker':
        return 'Elimu AI Worker'

    return username.replace('_', ' ').replace('-', ' ').title()


# ── Category meta helpers ─────────────────────────────────────────────────────
CATEGORY_META = {
    'kcse':           {'icon': '📘', 'desc': 'Past papers, notes and subject mastery for national exams.'},
    'kcse-revision':  {'icon': '📘', 'desc': 'KCSE revision resources and past papers.'},
    'cbc':            {'icon': '🎯', 'desc': 'Competency-based learning support for parents and teachers.'},
    'cbc-curriculum': {'icon': '🎯', 'desc': 'CBC curriculum resources and designs.'},
    'revision':       {'icon': '📝', 'desc': 'Exam strategies, schedules and past-paper walkthroughs.'},
    'teachers':       {'icon': '🧑‍🏫', 'desc': 'Pedagogy, classroom resources and CPD conversations.'},
    'parents':        {'icon': '👨‍👩‍👧', 'desc': 'Family engagement, homework help and parental guidance.'},
}

@register.filter
def category_icon(slug):
    return CATEGORY_META.get((slug or '').lower(), {}).get('icon', '💬')

@register.filter
def category_desc(slug):
    return CATEGORY_META.get((slug or '').lower(), {}).get('desc', 'Focused academic discussions.')