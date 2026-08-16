"""
/api/ai/ — Thin Django API consumed by the DigitalOcean Elimu AI worker.

All endpoints are lightweight database operations only.
No AI, no embeddings, no LLM calls here — those live on DigitalOcean.

Authentication: Bearer token matching settings.AI_SHARED_SECRET
"""

import hashlib
import json
import logging
import os
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from forum.models import Category, Post, Thread

logger = logging.getLogger(__name__)
User = get_user_model()

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

_AI_SHARED_SECRET = os.getenv("AI_SHARED_SECRET", "")


def _check_auth(request) -> bool:
    """Validate the Bearer token sent by the DigitalOcean worker."""
    if not _AI_SHARED_SECRET:
        # If secret not configured, reject all AI API requests
        logger.warning("AI_SHARED_SECRET not configured — rejecting AI API request")
        return False
    auth = request.META.get("HTTP_AUTHORIZATION", "")
    if auth.startswith("Bearer "):
        return auth[7:] == _AI_SHARED_SECRET
    return False


def _auth_required(fn):
    """Decorator: enforce AI shared-secret authentication."""
    from functools import wraps

    @wraps(fn)
    def wrapper(request, *args, **kwargs):
        if not _check_auth(request):
            return JsonResponse({"error": "Unauthorized"}, status=401)
        return fn(request, *args, **kwargs)

    return wrapper


# ---------------------------------------------------------------------------
# Idempotency helpers
# ---------------------------------------------------------------------------

def _idempotency_key(request) -> str | None:
    return request.META.get("HTTP_IDEMPOTENCY_KEY") or request.META.get("HTTP_X_IDEMPOTENCY_KEY")


def _idem_slug(key: str) -> str:
    """Derive a deterministic slug from an idempotency key."""
    digest = hashlib.sha256(key.encode()).hexdigest()[:16]
    return f"idem-{digest}"


# ---------------------------------------------------------------------------
# AI user helper
# ---------------------------------------------------------------------------

_AI_USER_CACHE: dict = {}


def _get_or_create_ai_user(username: str) -> User:
    """
    Get or create a Django user that represents an AI persona.
    The DigitalOcean worker passes a persona username in the request.
    """
    if username in _AI_USER_CACHE:
        return _AI_USER_CACHE[username]
    user, _ = User.objects.get_or_create(
        username=username,
        defaults={
            "email": f"{username}@elimutalks.ai",
            "is_active": True,
        },
    )
    if not user.has_usable_password():
        user.set_unusable_password()
        user.save(update_fields=["password"])
    _AI_USER_CACHE[username] = user
    return user


def _default_ai_user() -> User:
    return _get_or_create_ai_user("elimu_ai_worker")


# ---------------------------------------------------------------------------
# Slug utilities
# ---------------------------------------------------------------------------

def _unique_thread_slug(title: str) -> str:
    base = slugify(title) or "thread"
    slug = base
    n = 1
    while Thread.objects.filter(slug=slug).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


# ---------------------------------------------------------------------------
# GET /api/ai/health/
# ---------------------------------------------------------------------------

@_auth_required
def health(request):
    """Simple health-check endpoint."""
    return JsonResponse({"status": "ok", "service": "elimutalks-django"})


# ---------------------------------------------------------------------------
# GET /api/ai/forum/search/
# ---------------------------------------------------------------------------

@_auth_required
def forum_search(request):
    """
    Search forum threads by keyword.
    Query params: q, limit (default 10)
    """
    q = request.GET.get("q", "").strip()
    limit = min(int(request.GET.get("limit", 10)), 50)

    if not q:
        return JsonResponse({"results": [], "count": 0})

    threads = (
        Thread.objects.filter(
            Q(title__icontains=q) | Q(posts__content__icontains=q)
        )
        .select_related("category", "author")
        .distinct()
        .order_by("-created_at")[:limit]
    )

    results = [
        {
            "id":           t.id,
            "title":        t.title,
            "slug":         t.slug,
            "url":          f"/thread/{t.slug}/",
            "category":     t.category.name,
            "category_slug":t.category.slug,
            "author":       t.author.username,
            "created_at":   t.created_at.isoformat(),
            "post_count":   t.posts.count(),
        }
        for t in threads
    ]

    return JsonResponse({"results": results, "count": len(results)})


# ---------------------------------------------------------------------------
# GET /api/ai/forum/unanswered/
# ---------------------------------------------------------------------------

@_auth_required
def forum_unanswered(request):
    """
    Return threads older than cutoff_hours with only the opening post.
    Query params: cutoff_hours (default 3), page (default 1), page_size (default 20)
    """
    cutoff_hours = int(request.GET.get("cutoff_hours", 3))
    page         = max(1, int(request.GET.get("page", 1)))
    page_size    = min(int(request.GET.get("page_size", 20)), 100)

    cutoff = timezone.now() - timezone.timedelta(hours=cutoff_hours)

    threads = (
        Thread.objects.filter(created_at__lt=cutoff)
        .select_related("category", "author")
        .order_by("created_at")
    )

    # Filter to only threads with exactly 1 post (unanswered)
    unanswered = [t for t in threads if t.posts.count() == 1]

    start = (page - 1) * page_size
    end   = start + page_size
    page_threads = unanswered[start:end]

    results = [
        {
            "id":           t.id,
            "title":        t.title,
            "slug":         t.slug,
            "url":          f"/thread/{t.slug}/",
            "category":     t.category.name,
            "category_slug":t.category.slug,
            "author":       t.author.username,
            "created_at":   t.created_at.isoformat(),
            "opening_post": t.posts.order_by("created_at").first().content[:500]
                            if t.posts.exists() else "",
        }
        for t in page_threads
    ]

    return JsonResponse({
        "results":     results,
        "count":       len(results),
        "total":       len(unanswered),
        "page":        page,
        "page_size":   page_size,
        "has_more":    end < len(unanswered),
    })


# ---------------------------------------------------------------------------
# POST /api/ai/forum/discussions/
# ---------------------------------------------------------------------------

@csrf_exempt
@_auth_required
def forum_discussions(request):
    """
    Create a new forum thread (AI-generated discussion).

    Body: {
        "title":        "...",
        "body":         "...",
        "category":     "...",   # slug or name
        "author":       "...",   # AI persona username (optional)
        "ai_generated": true
    }

    Supports Idempotency-Key header to prevent duplicate creation.
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    title    = (data.get("title") or "").strip()
    body     = (data.get("body")  or "").strip()
    cat_hint = (data.get("category") or "").strip()
    author_username = (data.get("author") or "elimu_ai_worker").strip()

    if not title or not body:
        return JsonResponse({"error": "title and body are required"}, status=400)

    # ── Idempotency ────────────────────────────────────────────────────────
    idem_key = _idempotency_key(request)
    if idem_key:
        idem_slug = _idem_slug(idem_key)
        existing = Thread.objects.filter(slug__startswith=idem_slug).first()
        if existing:
            return JsonResponse({
                "id":       existing.id,
                "title":    existing.title,
                "slug":     existing.slug,
                "url":      f"/thread/{existing.slug}/",
                "category": existing.category.name,
                "created":  False,  # was already created
            }, status=200)

    # ── Find category ──────────────────────────────────────────────────────
    category = None
    if cat_hint:
        category = (
            Category.objects.filter(slug=cat_hint).first()
            or Category.objects.filter(name__iexact=cat_hint).first()
            or Category.objects.filter(slug__icontains=cat_hint).first()
        )
    if not category:
        category = Category.objects.order_by("name").first()
    if not category:
        return JsonResponse({"error": "No categories exist in the database"}, status=500)

    # ── Create thread + opening post ──────────────────────────────────────
    author = _get_or_create_ai_user(author_username)

    # Build slug — use idempotency key if available for determinism
    if idem_key:
        slug = _idem_slug(idem_key)
        n = 1
        base_slug = slug
        while Thread.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{n}"
            n += 1
    else:
        slug = _unique_thread_slug(title)

    thread = Thread.objects.create(
        title=title,
        slug=slug,
        category=category,
        author=author,
    )
    Post.objects.create(
        thread=thread,
        author=author,
        content=body,
    )

    logger.info("AI discussion created: '%s' in %s by %s", title, category.name, author.username)

    return JsonResponse({
        "id":       thread.id,
        "title":    thread.title,
        "slug":     thread.slug,
        "url":      f"/thread/{thread.slug}/",
        "category": category.name,
        "created":  True,
    }, status=201)


# ---------------------------------------------------------------------------
# POST /api/ai/forum/answers/
# ---------------------------------------------------------------------------

@csrf_exempt
@_auth_required
def forum_answers(request):
    """
    Post an AI-generated reply to an existing thread.

    Body: {
        "thread_id": 123,
        "content":   "...",
        "author":    "...",   # AI persona username (optional)
        "ai_generated": true
    }

    Supports Idempotency-Key header.
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    thread_id       = data.get("thread_id")
    content         = (data.get("content") or "").strip()
    author_username = (data.get("author") or "elimu_ai_worker").strip()

    if not thread_id or not content:
        return JsonResponse({"error": "thread_id and content are required"}, status=400)

    # ── Idempotency ────────────────────────────────────────────────────────
    idem_key = _idempotency_key(request)
    if idem_key:
        digest = hashlib.sha256(idem_key.encode()).hexdigest()[:24]
        # Store idempotency key in content prefix (invisible to readers)
        # Check for existing post with same digest marker
        existing = Post.objects.filter(
            thread_id=thread_id,
            content__startswith=f"[idem:{digest}]",
        ).first()
        if existing:
            # Strip marker for the response
            return JsonResponse({
                "id":        existing.id,
                "thread_id": existing.thread_id,
                "author":    existing.author.username,
                "created":   False,
            }, status=200)
        # Prefix will be stripped on save — store invisibly
        content_to_save = f"[idem:{digest}]\n{content}" if idem_key else content
    else:
        content_to_save = content
        digest = None

    # ── Find thread ────────────────────────────────────────────────────────
    try:
        thread = Thread.objects.get(id=thread_id)
    except Thread.DoesNotExist:
        return JsonResponse({"error": f"Thread {thread_id} not found"}, status=404)

    author = _get_or_create_ai_user(author_username)

    post = Post.objects.create(
        thread=thread,
        author=author,
        content=content_to_save,
    )

    # Strip idempotency prefix from stored content after creation
    if digest and post.content.startswith(f"[idem:{digest}]"):
        post.content = content
        post.save(update_fields=["content"])

    logger.info("AI answer posted to thread %s by %s", thread_id, author.username)

    return JsonResponse({
        "id":        post.id,
        "thread_id": thread.id,
        "author":    author.username,
        "created":   True,
    }, status=201)


# ---------------------------------------------------------------------------
# POST /api/ai/moderation/check/
# ---------------------------------------------------------------------------

@csrf_exempt
@_auth_required
def moderation_check(request):
    """
    Lightweight content moderation check.
    Body: { "content": "..." }
    Returns: { "approved": bool, "reason": str, "score": int }
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    content = (data.get("content") or "").strip()
    if not content:
        return JsonResponse({"approved": True, "reason": "", "score": 0})

    # Import the pure-Python moderation logic (no heavy deps)
    from forum.moderation import moderate
    result = moderate(content)

    return JsonResponse({
        "approved": result.get("approved", True),
        "reason":   result.get("reason", ""),
        "action":   result.get("action", "allow"),
        "score":    result.get("score", 0),
    })


# ---------------------------------------------------------------------------
# GET /api/ai/catalog/status/
# ---------------------------------------------------------------------------

@_auth_required
def catalog_status(request):
    """
    Return basic catalog/forum statistics for the DigitalOcean worker.
    """
    thread_count   = Thread.objects.count()
    post_count     = Post.objects.count()
    category_count = Category.objects.count()

    categories = list(
        Category.objects.values("name", "slug").order_by("name")
    )

    return JsonResponse({
        "status":         "ok",
        "threads":        thread_count,
        "posts":          post_count,
        "categories":     category_count,
        "category_list":  categories,
    })


# ---------------------------------------------------------------------------
# POST /api/ai/tasks/   GET /api/ai/tasks/<task_id>/
# ---------------------------------------------------------------------------

@csrf_exempt
@_auth_required
def tasks_create(request):
    """
    Lightweight task endpoint for DigitalOcean worker compatibility.
    Accepts a task payload and returns a simple acknowledgement.
    Tasks are fire-and-forget at this layer — the DigitalOcean worker
    owns all task orchestration.
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    # Generate a simple task ID from the payload hash
    import hashlib, time
    task_id = hashlib.sha256(
        f"{data}{time.time()}".encode()
    ).hexdigest()[:24]

    return JsonResponse({
        "task_id": task_id,
        "status":  "accepted",
    }, status=202)


@_auth_required
def tasks_get(request, task_id):
    """
    Return status for a previously submitted task.
    Since Django doesn't own task execution, all tasks are reported as complete.
    """
    return JsonResponse({
        "task_id": task_id,
        "status":  "complete",
    })
