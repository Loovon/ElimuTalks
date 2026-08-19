from django.shortcuts import render
import os
from datetime import timedelta

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from forum.models import Post, Thread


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


@csrf_exempt
def unanswered_threads(request):
    """
    GET /api/ai/forum/unanswered/

    Returns forum threads that have no recent answer from the
    AI worker and are eligible for autonomous answering.

    Supported query parameters:
        cutoff_hours
        page
        page_size
    """

    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    if not _check_ai_secret(request):
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        cutoff_hours = int(request.GET.get("cutoff_hours", "3"))
    except ValueError:
        cutoff_hours = 3

    try:
        page = int(request.GET.get("page", "1"))
    except ValueError:
        page = 1

    try:
        page_size = int(request.GET.get("page_size", "50"))
    except ValueError:
        page_size = 50

    cutoff_hours = max(1, min(cutoff_hours, 168))
    page = max(1, page)
    page_size = max(1, min(page_size, 100))

    cutoff = timezone.now() - timedelta(hours=cutoff_hours)

    # Threads with no posts at all after the cutoff are unanswered.
    # Threads whose latest post is from the AI are also excluded.
    #
    # We deliberately inspect the latest post rather than assuming
    # the thread itself is unanswered.
    threads = (
        Thread.objects
        .select_related("category", "author")
        .prefetch_related("posts")
        .order_by("-created_at")
    )

    candidates = []

    for thread in threads:
        posts = list(thread.posts.all())

        if not posts:
            continue

        latest = posts[-1]

        # If the latest post was created before the cutoff, it is
        # not a recently active unanswered question.
        if latest.created_at < cutoff:
            continue

        username = getattr(latest.author, "username", "").lower()

        # Do not answer the worker's own latest post.
        if username == "elimu_ai_worker":
            continue

        candidates.append({
            "id": thread.id,
            "thread_id": thread.id,
            "title": thread.title,
            "slug": thread.slug,
            "category": thread.category.name if thread.category else "",
            "content": latest.content,
            "author": latest.author.username,
            "created_at": latest.created_at.isoformat(),
            "post_count": len(posts),
        })

    total = len(candidates)

    start = (page - 1) * page_size
    end = start + page_size

    return JsonResponse({
        "results": candidates[start:end],
        "count": total,
        "page": page,
        "page_size": page_size,
        "cutoff_hours": cutoff_hours,
    })


def active_threads(request):
    """
    GET /api/ai/forum/active/

    Returns active conversations suitable for autonomous
    discussion growth.

    Supported query parameters:
        min_posts
        max_posts
        limit
    """

    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    if not _check_ai_secret(request):
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        min_posts = int(request.GET.get("min_posts", "2"))
    except ValueError:
        min_posts = 2

    try:
        max_posts = int(request.GET.get("max_posts", "29"))
    except ValueError:
        max_posts = 29

    try:
        limit = int(request.GET.get("limit", "20"))
    except ValueError:
        limit = 20

    min_posts = max(1, min_posts)
    max_posts = max(min_posts, min(max_posts, 1000))
    limit = max(1, min(limit, 100))

    threads = (
        Thread.objects
        .select_related("category", "author")
        .prefetch_related("posts__author")
        .order_by("-created_at")
    )

    results = []

    for thread in threads:
        posts = list(thread.posts.all())
        post_count = len(posts)

        if post_count < min_posts or post_count > max_posts:
            continue

        latest = posts[-1] if posts else None

        results.append({
            "id": thread.id,
            "thread_id": thread.id,
            "title": thread.title,
            "slug": thread.slug,
            "category": thread.category.name if thread.category else "",
            "author": thread.author.username,
            "created_at": thread.created_at.isoformat(),
            "post_count": post_count,
            "latest_post": {
                "id": latest.id,
                "content": latest.content,
                "author": latest.author.username,
                "created_at": latest.created_at.isoformat(),
            } if latest else None,
        })

        if len(results) >= limit:
            break

    return JsonResponse({
        "results": results,
        "count": len(results),
        "min_posts": min_posts,
        "max_posts": max_posts,
        "limit": limit,
    })