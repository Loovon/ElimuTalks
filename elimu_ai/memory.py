"""
elimu_ai.memory

Conversation memory utilities.

Responsibilities
----------------
- Clean conversation history
- Limit conversation length
- Format history for the LLM
- Keep context across follow-up questions

This module does NOT store memory permanently.
It simply prepares conversation history before sending it to the LLM.
"""

from __future__ import annotations

from typing import List, Dict

MAX_HISTORY = 10


# ---------------------------------------------------------------------
# Normalize Conversation
# ---------------------------------------------------------------------

def normalize_history(history: List[Dict]) -> List[Dict]:
    """
    Ensure every message has the correct structure.

    Expected format:

    {
        "role": "user" | "assistant",
        "content": "..."
    }
    """

    cleaned = []

    if not history:
        return cleaned

    for message in history:

        if not isinstance(message, dict):
            continue

        role = message.get("role")
        content = message.get("content")

        if role not in ("user", "assistant"):
            continue

        if not content:
            continue

        cleaned.append(
            {
                "role": role,
                "content": str(content).strip(),
            }
        )

    return cleaned


# ---------------------------------------------------------------------
# Limit History
# ---------------------------------------------------------------------

def trim_history(history: List[Dict]) -> List[Dict]:
    """
    Keep only the most recent conversation turns.
    """

    history = normalize_history(history)

    if len(history) <= MAX_HISTORY:
        return history

    return history[-MAX_HISTORY:]


# ---------------------------------------------------------------------
# Build History
# ---------------------------------------------------------------------

def build_history(
    history: List[Dict],
    new_question: str | None = None,
) -> List[Dict]:
    """
    Prepare conversation history for the LLM.

    Optionally appends the newest user question.
    """

    history = trim_history(history)

    if new_question:

        history.append(
            {
                "role": "user",
                "content": new_question.strip(),
            }
        )

    return history


# ---------------------------------------------------------------------
# Last User Question
# ---------------------------------------------------------------------

def last_user_message(history: List[Dict]) -> str:

    history = normalize_history(history)

    for message in reversed(history):

        if message["role"] == "user":
            return message["content"]

    return ""


# ---------------------------------------------------------------------
# Last AI Response
# ---------------------------------------------------------------------

def last_assistant_message(history: List[Dict]) -> str:

    history = normalize_history(history)

    for message in reversed(history):

        if message["role"] == "assistant":
            return message["content"]

    return ""


# ---------------------------------------------------------------------
# Conversation Summary
# ---------------------------------------------------------------------

def conversation_text(history: List[Dict]) -> str:
    """
    Convert conversation history into plain text.

    Useful for logging, summarization,
    or feeding into retrieval.
    """

    history = trim_history(history)

    lines = []

    for message in history:

        speaker = (
            "Student"
            if message["role"] == "user"
            else "Elimu AI"
        )

        lines.append(f"{speaker}: {message['content']}")

    return "\n".join(lines)


# ---------------------------------------------------------------------
# Reset Memory
# ---------------------------------------------------------------------

def clear_history() -> List[Dict]:
    """
    Returns a fresh empty conversation.
    """

    return []
