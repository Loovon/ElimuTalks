# config/ai_service.py
"""
Bridge between Django (Vercel) and the Elimu AI server (DigitalOcean).

Django only determines the persona and forwards the request to the
FastAPI AI service. If the AI service is unavailable, a friendly
fallback response is returned.
"""

import requests

from elimu_ai.router import decide_persona

__all__ = ["ask_agent", "get_persona"]

FASTAPI_URL = "http://143.198.26.89:8000/chat"

MPESA_PAY = "https://www.elimulibrary.com/pay/"


def _enrich(answer: str) -> str:
    """
    Add payment instructions whenever Elimu Library links are returned.
    """
    if (
        answer
        and "elimulibrary.com" in answer.lower()
        and "/pay/" not in answer.lower()
    ):
        answer += (
            "\n\n"
            f"Documents cost KES 100–399.\n"
            f"Pay via M-Pesa Till 323253 or online:\n"
            f"{MPESA_PAY}"
        )

    return answer


def get_persona(message: str) -> str:
    """
    Detect which AI persona should answer.
    """
    try:
        return decide_persona(message)
    except Exception:
        return "teacher"


def ask_agent(message: str, history=None) -> dict:
    """
    Send the request to the FastAPI AI server.

    Returns:
        {
            "answer": "...",
            "persona": "...",
            "sources": [...]
        }
    """

    if history is None:
        history = []

    persona = get_persona(message)

    try:
        response = requests.post(
            FASTAPI_URL,
            json={
                "message": message,
                "history": history,
                "persona": persona,
            },
            timeout=60,
        )

        response.raise_for_status()

        data = response.json()

        answer = data.get("answer", "")
        sources = data.get("sources", [])

        if not answer:
            answer = (
                "I couldn't find a suitable answer from the AI service."
            )

    except requests.exceptions.RequestException:

        answer = (
            "The Elimu AI service is currently unavailable. "
            "Please try again in a few moments."
        )

        sources = []

    answer = _enrich(answer)

    return {
        "answer": answer,
        "persona": persona,
        "sources": sources,
    }
