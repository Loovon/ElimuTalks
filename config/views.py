# config/views.py

import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .ai_service import ask_ai


@csrf_exempt          # AJAX from the same origin sends the CSRF token via header;
@require_POST         # using csrf_exempt here and relying on JS fetch with credentials
def ai_ask(request):
    try:
        data = json.loads(request.body)
        question = data.get("question", "").strip()
        if not question:
            return JsonResponse({"error": "Question cannot be empty."}, status=400)
        answer = ask_ai(question)
        return JsonResponse({"question": question, "answer": answer})
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON."}, status=400)
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500)
