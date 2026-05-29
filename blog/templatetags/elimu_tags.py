from django import template
from django.utils.safestring import mark_safe
import re

register = template.Library()

# Simple contextual linker for Elimu Library keywords -> URLs
MAP = {
    r'KCSE': 'https://elimulibrary.example.org/kcse',
    r'CBC': 'https://elimulibrary.example.org/cbc',
    r'Revision': 'https://elimulibrary.example.org/revision',
}


@register.filter
def link_elimu(value):
    text = str(value)
    for kw, url in MAP.items():
        pattern = re.compile(r"\b(" + kw + r")\b", flags=re.IGNORECASE)
        text = pattern.sub(r'<a href="' + url + r'">\1</a>', text)
    return mark_safe(text)
