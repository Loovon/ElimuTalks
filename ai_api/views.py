from django.shortcuts import render
import os
from datetime import timedelta

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from forum.models import Post


def _check_ai_secret(request):
    expected = os.getenv("AI_SHARED_SECRET", "")
    received = request.headers.get("Authorization", "")

    if not expected:
        return False

    return received == f"Bearer {expected}"


@csrf_exempt
def moderation_check(request):
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    if not _check_ai_secret(request):
        return JsonResponse({"error": "Unauthorized"}, status=401)

    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    content = str(data.get("content", "")).strip()

    if not content:
        return JsonResponse({
            "approved": False,
            "reason": "Empty content",
            "action": "reject",
            "score": 100,
        })

    spam_patterns = [
        "buy now",
        "click here",
        "free money",
        "you have won",
        "congratulations you have won",
        "whatsapp me",
        "call me on",
        "send me your number",
        "guaranteed income",
        "make money fast",
    ]

    lower = content.lower()

    for pattern in spam_patterns:
        if pattern in lower:
            return JsonResponse({
                "approved": False,
                "reason": f"Possible spam: {pattern}",
                "action": "flag",
                "score": 90,
            })

    if len(content) < 5:
        return JsonResponse({
            "approved": False,
            "reason": "Content too short",
            "action": "reject",
            "score": 80,
        })

    return JsonResponse({
        "approved": True,
        "reason": "",
        "action": "allow",
        "score": 0,
    })


def recent_posts(request):
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    if not _check_ai_secret(request):
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        hours = int(request.GET.get("hours", "1"))
    except ValueError:
        hours = 1

    hours = max(1, min(hours, 24))

    cutoff = timezone.now() - timedelta(hours=hours)

    posts = (
        Post.objects
        .filter(created_at__gte=cutoff)
        .select_related("thread", "author")
        .order_by("-created_at")
    )

    results = []

    for post in posts:
        results.append({
            "id": post.id,
            "thread_id": post.thread_id,
            "content": post.content,
            "author": post.author.username,
            "created_at": post.created_at.isoformat(),
        })

    return JsonResponse({
        "results": results,
        "count": len(results),
        "hours": hours,
    })

# Create your views here.
