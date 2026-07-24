# config/ai_service.py
# Bridge between Django and the Elimu AI agent.
# Only file that touches sys.path.

import sys
import os
import re
import requests

FASTAPI_URL = "http://143.198.26.89:8000/chat"
if _AGENT_ROOT not in sys.path:
    sys.path.insert(0, _AGENT_ROOT)

os.environ.setdefault("CHROMA_DB_PATH", os.path.join(_AGENT_ROOT, "chroma_db"))

from elimu_ai.router import decide_persona

__all__ = ["ask_agent", "get_persona"]

_MPESA_PAY = "https://www.elimulibrary.com/pay/"


def _enrich(answer: str) -> str:
    """Ensure M-Pesa link is present whenever Elimu Library is mentioned."""
    if answer and "elimulibrary.com" in answer and "/pay/" not in answer:
        answer += f"\n\nDocuments cost KES 100–399. Pay via M-Pesa Till 323253 or online: {_MPESA_PAY}"
    return answer


def get_persona(message: str) -> str:
    try:
        return decide_persona(message)
    except Exception:
        return "teacher"


def ask_agent(message: str, history: list = None) -> dict:
    """
    Run the Elimu AI agent with full conversation history.

    Returns:
        {"answer": str, "persona": str}
    """
    if history is None:
        history = []

    persona = get_persona(message)

    try:
        if persona == "teacher":
                    try:
            r = requests.post(
                FASTAPI_URL,
                json={"message": message},
                timeout=60,
            )
        
            r.raise_for_status()
        
            data = r.json()
        
            answer = data.get("answer", "")
        
        except Exception:
            from elimu_ai.tools.teacher import teacher_response
        
            answer = teacher_response(
                message,
                history=history,
            )

        elif persona == "librarian":
            from elimu_ai.tools.library import recommend_materials
            answer = recommend_materials(message)

        elif persona == "quiz":
            from elimu_ai.tools.quiz import generate_quiz
            answer = generate_quiz(message)

        elif persona == "community":
            from elimu_ai.tools.community import create_discussion
            answer = create_discussion(message)

        else:
            from elimu_ai.tools.teacher import teacher_response
            answer = teacher_response(message, history=history)

    except Exception as exc:
        from urllib.parse import quote
        fallback_link = "https://www.elimulibrary.com/?s=" + quote(message)
        answer = (
            f"Sorry, I ran into a small issue there. "
            f"You can search the Elimu Library directly here: {fallback_link}"
        )

    if not answer:
        from urllib.parse import quote
        answer = (
            "I don't have that in the Elimu Library right now. "
            "Try searching here: https://www.elimulibrary.com/?s=" + quote(message)
        )

    answer = _enrich(answer)

    return {
    "answer": answer,
    "persona": persona,
    "sources": sources if "sources" in locals() else [],
}
