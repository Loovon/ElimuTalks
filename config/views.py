# config/views.py

import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .ai_service import ask_agent

PERSONA_META = {
    "teacher":   {"label": "Teacher AI",   "color": "#2f9d6a"},
    "librarian": {"label": "Librarian AI", "color": "#c9a84c"},
    "quiz":      {"label": "Quiz AI",      "color": "#6366f1"},
    "community": {"label": "Community AI", "color": "#0ea5e9"},
    "moderator": {"label": "Moderator AI", "color": "#64748b"},
}


@csrf_exempt
@require_POST
def ai_ask(request):
    """
    POST /ai/ask/
    Body: { "question": "...", "history": [{role, content}, ...] }
    """
    try:
        data     = json.loads(request.body)
        question = data.get("question", "").strip()
        history  = data.get("history", [])

        if not question:
            return JsonResponse({"error": "Question cannot be empty."}, status=400)

        # Sanitise history — only keep role + content, cap at 10 turns
        clean_history = [
            {"role": m["role"], "content": str(m["content"])}
            for m in history
            if isinstance(m, dict) and m.get("role") in ("user", "assistant")
        ][-10:]

        result  = ask_agent(question, history=clean_history)
        persona = result.get("persona", "teacher")
        meta    = PERSONA_META.get(persona, PERSONA_META["teacher"])

        return JsonResponse({
            "question":      question,
            "answer":        result["answer"],
            "persona":       persona,
            "persona_label": meta["label"],
            "persona_color": meta["color"],
        })

    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON."}, status=400)
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500)
