# config/ai_service.py
"""
Thin bridge for the /ai/ask/ widget endpoint.
Forwards chat requests to the DigitalOcean FastAPI AI service.
No local AI processing — all reasoning is on DigitalOcean.
"""

import os
import logging
import requests

logger = logging.getLogger(__name__)

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "").rstrip("/")

__all__ = ["ask_agent"]


def ask_agent(message: str, history: list = None, session_key: str = None, user=None) -> dict:
    """
    Forward a chat request to the DigitalOcean AI service.
    Returns {"answer": str, "persona": str, "sources": list}
    """
    if history is None:
        history = []

    if not AI_SERVICE_URL:
        logger.warning("AI_SERVICE_URL not configured — AI chat unavailable")
        return {
            "answer": "The AI service is not configured. Please contact support.",
            "persona": "teacher",
            "sources": [],
            "ctx": {},
        }

    try:
        resp = requests.post(
            f"{AI_SERVICE_URL}/chat",
            json={"message": message, "history": history},
            headers={"Authorization": f"Bearer {os.getenv('AI_SHARED_SECRET', '')}"},
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "answer":  data.get("answer", ""),
            "persona": data.get("persona", "teacher"),
            "sources": data.get("sources", []),
            "ctx":     data.get("ctx", {}),
        }
    except requests.exceptions.RequestException as exc:
        logger.error("AI service unavailable: %s", exc)
        return {
            "answer": (
                "The Elimu AI service is temporarily unavailable. "
                "Please try again in a few moments."
            ),
            "persona": "teacher",
            "sources": [],
            "ctx": {},
        }
