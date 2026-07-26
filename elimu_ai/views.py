import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from elimu_ai.agent import run_agent
from elimu_ai.router import decide_persona


PERSONA_META = {
    "teacher": {
        "label": "Teacher AI",
        "color": "#2f9d6a",
    },
    "librarian": {
        "label": "Librarian AI",
        "color": "#c9a84c",
    },
    "quiz": {
        "label": "Quiz AI",
        "color": "#6366f1",
    },
    "community": {
        "label": "Community AI",
        "color": "#0ea5e9",
    },
    "moderator": {
        "label": "Moderator AI",
        "color": "#64748b",
    },
}


@csrf_exempt
@require_POST
def ask_ai(request):
    """
    POST /ai/ask/

    {
        "question": "...",
        "history": [...]
    }
    """

    try:

        body = json.loads(request.body)

        question = body.get("question", "").strip()

        history = body.get("history", [])

        if not question:
            return JsonResponse(
                {"error": "Question cannot be empty."},
                status=400,
            )

        history = [
            {
                "role": item["role"],
                "content": str(item["content"]),
            }
            for item in history
            if isinstance(item, dict)
            and item.get("role") in ("user", "assistant")
        ][-10:]

        answer = run_agent(
            question=question,
            history=history,
        )

        persona = decide_persona(question)

        meta = PERSONA_META.get(
            persona,
            PERSONA_META["teacher"],
        )

        return JsonResponse(
            {
                "question": question,
                "answer": answer,
                "persona": persona,
                "persona_label": meta["label"],
                "persona_color": meta["color"],
            }
        )

    except json.JSONDecodeError:

        return JsonResponse(
            {"error": "Invalid JSON."},
            status=400,
        )

    except Exception as e:

        return JsonResponse(
            {"error": str(e)},
            status=500,
        )
