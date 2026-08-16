"""
ElimuTalks AI Moderator

Responsibilities
----------------
• Detect spam
• Detect scams
• Detect fake Elimu Library links
• Detect offensive language
• Detect duplicate posts
• Detect bot behaviour
• Clean post text
"""

import re

SPAM_WORDS = [
    "free money",
    "earn money fast",
    "bitcoin investment",
    "forex",
    "crypto signal",
    "casino",
    "betting",
    "aviator",
    "1xbet",
    "melbet",
    "1xbet",
    "stake.com",
    "telegram group",
    "join my whatsapp",
    "click this link",
    "dm me",
]

BAD_WORDS = [
    "fuck",
    "shit",
    "bitch",
    "idiot",
    "stupid",
    "asshole",
]

ELIMU_DOMAINS = [
    "elimulibrary.com",
    "elimutalks.com",
]


def clean_text(text):
    """
    Remove repeated spaces.
    """

    text = re.sub(r"\s+", " ", text)
    return text.strip()


def has_external_links(text):
    """
    Detect external links.
    """

    urls = re.findall(r"https?://[^\s]+", text)

    bad = []

    for url in urls:

        allowed = False

        for domain in ELIMU_DOMAINS:
            if domain in url:
                allowed = True

        if not allowed:
            bad.append(url)

    return bad


def looks_like_spam(text):

    lower = text.lower()

    score = 0

    for word in SPAM_WORDS:

        if word in lower:
            score += 20

    if len(re.findall(r"https?://", lower)) > 2:
        score += 40

    if lower.count("!!!") >= 2:
        score += 15

    if len(re.findall(r"[A-Z]{6,}", text)) >= 3:
        score += 15

    return score


def contains_profanity(text):

    lower = text.lower()

    found = []

    for word in BAD_WORDS:
        if word in lower:
            found.append(word)

    return found


def duplicate_post(text):

    """
    Placeholder.

    Later we'll compare against Chroma
    or previous forum posts.
    """

    return False


def moderate(text, user=None):

    clean = clean_text(text)

    result = {
        "approved": True,
        "action": "allow",
        "reason": "",
        "score": 0,
        "clean_text": clean,
    }

    spam_score = looks_like_spam(clean)

    result["score"] += spam_score

    bad_links = has_external_links(clean)

    if bad_links:
        result["approved"] = False
        result["action"] = "reject"
        result["reason"] = (
            "External links are not allowed.\n"
            "Only Elimu Library and ElimuTalks links may be posted."
        )
        return result

    profanity = contains_profanity(clean)

    if profanity:
        result["approved"] = False
        result["action"] = "reject"
        result["reason"] = (
            "Your post contains offensive language."
        )
        return result

    if spam_score >= 40:
        result["approved"] = False
        result["action"] = "reject"
        result["reason"] = "Spam detected."
        return result

    if duplicate_post(clean):
        result["approved"] = False
        result["action"] = "reject"
        result["reason"] = "Duplicate discussion detected."
        return result

    
    return result

