import os
import requests

AI_URL = os.getenv("AI_SERVICE_URL")
SECRET = os.getenv("AI_SHARED_SECRET")


def ask_ai(question, history=None):
    response = requests.post(
        f"{AI_URL}/chat",
        json={
            "question": question,
            "history": history or []
        },
        headers={
            "Authorization": f"Bearer {SECRET}"
        },
        timeout=60,
    )

    response.raise_for_status()
    return response.json()