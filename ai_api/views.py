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



@csrf_exempt
def post_ai_answer(request):
    """
    POST /api/ai/forum/answers/

    Allows the autonomous AI worker to post an answer to an
    existing forum thread.

    Expected JSON:
        {
            "thread_id": 123,
            "content": "AI answer...",
            "idempotency_key": "..."
        }
    """

    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    if not _check_ai_secret(request):
        return JsonResponse({"error": "Unauthorized"}, status=401)

    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    thread_id = data.get("thread_id")
    content = str(data.get("content", "")).strip()
    idempotency_key = str(data.get("idempotency_key", "")).strip()

    if not thread_id:
        return JsonResponse({
            "error": "thread_id is required"
        }, status=400)

    if not content:
        return JsonResponse({
            "error": "content is required"
        }, status=400)

    try:
        thread = (
            Thread.objects
            .select_related("category")
            .get(id=thread_id)
        )
    except Thread.DoesNotExist:
        return JsonResponse({
            "error": "Thread not found",
            "thread_id": thread_id,
        }, status=404)

    # ---------------------------------------------------------
    # Idempotency protection
    # ---------------------------------------------------------
    #
    # We do not create a new database architecture here.
    # The worker already supplies an idempotency key.
    #
    # Store/check the key through Django's cache so a retry of
    # the same operation cannot create another identical post.
    #
    from django.core.cache import cache

    cache_key = None

    if idempotency_key:
        cache_key = f"elimu-ai-answer:{idempotency_key}"

        existing_post_id = cache.get(cache_key)

        if existing_post_id:
            try:
                existing_post = Post.objects.get(id=existing_post_id)

                return JsonResponse({
                    "success": True,
                    "created": False,
                    "duplicate": True,
                    "post_id": existing_post.id,
                    "thread_id": thread.id,
                    "message": "Idempotent retry — existing answer returned.",
                })
            except Post.DoesNotExist:
                cache.delete(cache_key)

    # ---------------------------------------------------------
    # Find the AI worker account
    # ---------------------------------------------------------

    from django.contrib.auth.models import User

    ai_user = User.objects.filter(
        username="elimu_ai_worker"
    ).first()

    if not ai_user:
        return JsonResponse({
            "error": "AI worker user does not exist",
            "username": "elimu_ai_worker",
        }, status=500)

    # ---------------------------------------------------------
    # Create the forum post
    # ---------------------------------------------------------

    post = Post.objects.create(
        thread=thread,
        author=ai_user,
        content=content,
    )

    # ---------------------------------------------------------
    # Remember successful operation for idempotent retries
    # ---------------------------------------------------------

    if cache_key:
        cache.set(
            cache_key,
            post.id,
            timeout=60 * 60 * 24 * 7,
        )

    return JsonResponse({
        "success": True,
        "created": True,
        "duplicate": False,
        "post_id": post.id,
        "thread_id": thread.id,
        "thread_slug": thread.slug,
        "author": ai_user.username,
        "created_at": post.created_at.isoformat(),
    }, status=201)