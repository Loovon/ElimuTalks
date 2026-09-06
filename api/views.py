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

AI_FAILURE_PATTERNS = (
    "elimu ai could not generate a response",
    "could not generate a response",
    "failed to generate response",
    "generation failed",
    "failed to generate",
    "could not generate",
    "please try again in a moment",
    "internal server error",
    "500 internal server error",
    "traceback",
    "api error",
    "provider error",
    "request failed",
    "exception occurred",
    "error while generating",
    "unable to generate",
    "not able to generate",
    "i couldn't generate",
)


def _looks_like_failed_ai_generation(text: str | None) -> bool:
    """Reject known AI-generation failure artifacts before publication."""
    if text is None:
        return True

    cleaned = " ".join(str(text).strip().split())
    if not cleaned:
        return True

    lowered = cleaned.lower()
    if lowered in {"none", "null", "undefined"}:
        return True

    if any(marker in lowered for marker in AI_FAILURE_PATTERNS):
        return True

    if "error" in lowered and ("generate" in lowered or "response" in lowered or "try again" in lowered or "could not" in lowered):
        return True

    if "traceback" in lowered or "internal server error" in lowered:
        return True

    return False


def _validate_ai_publication_payload(kind: str, data: dict, *, title: str = "", body: str = "") -> tuple[bool, str | None]:
    """Reject non-content failure responses from AI before they reach the forum."""
    content = (body or title or "").strip()
    if not content:
        return False, "empty generation"

    if _looks_like_failed_ai_generation(content):
        logger.warning(
            "Rejecting invalid AI publication: kind=%s persona_key=%s ai_username=%s reason=failed_generation",
            kind,
            str(data.get("persona_key") or "none"),
            str(data.get("ai_username") or "none"),
        )
        return False, "failed_generation"

    if title and _looks_like_failed_ai_generation(title):
        logger.warning(
            "Rejecting invalid AI publication: kind=%s persona_key=%s ai_username=%s reason=invalid_title",
            kind,
            str(data.get("persona_key") or "none"),
            str(data.get("ai_username") or "none"),
        )
        return False, "invalid_title"

    return True, None


def _assign_human_display_name(user: User, display_name: str | None) -> None:
    """Persist the human-readable display name for AI persona authors."""
    if not display_name or not display_name.strip():
        return

    display_name = display_name.strip()
    current_name = user.get_full_name().strip()
    if current_name == display_name:
        return

    parts = [p for p in display_name.split() if p]
    if len(parts) >= 2:
        user.first_name = parts[0]
        user.last_name = " ".join(parts[1:])
    else:
        user.first_name = display_name
        user.last_name = ""

    user.save(update_fields=["first_name", "last_name"])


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
# AI user helpers (legacy + fallback)
# ---------------------------------------------------------------------------

_AI_USER_CACHE: dict = {}


def _get_or_create_ai_user(username: str) -> User:
    """
    Get or create a Django user for a given username.
    Used for the fallback/legacy path only.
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
# Persona resolution helper
# ---------------------------------------------------------------------------

def _resolve_ai_persona_user(data: dict) -> tuple:
    """
    Resolve the correct Django User for an AI persona request.

    Priority:
    1. ai_username field (stable username from DigitalOcean worker)
    2. author field (legacy fallback)
    3. elimu_ai_worker (default fallback for requests without any persona info)

    Returns:
        (user, error_response_or_None)
        If error_response is not None, return it immediately to the caller.

        Rules:
        - If ai_username is supplied, get-or-create the stable persona user.
        - If only the legacy 'author' field is supplied, use get-or-create
            (backward compat with old worker versions).
    - If nothing is supplied, use the elimu_ai_worker fallback.
    """
    persona_key  = str(data.get("persona_key",    "") or "").strip()
    ai_username  = str(data.get("ai_username",    "") or "").strip()
    ai_display   = str(data.get("ai_display_name","") or "").strip()
    ai_role      = str(data.get("ai_role",        "") or "").strip()
    legacy_author= str(data.get("author",         "") or "").strip()

    # ── Case 1: named persona (preferred path) ────────────────────────────
    if ai_username:
        user, created = User.objects.get_or_create(
            username=ai_username,
            defaults={
                "email": f"{ai_username}@elimutalks.ai",
                "is_active": True,
            },
        )

        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
            logger.info(
                "AI persona user created: persona_key=%s ai_username=%s display=%s role=%s",
                persona_key or "none", ai_username, ai_display or "none", ai_role or "none",
            )
        else:
            logger.info(
                "AI persona resolved: persona_key=%s ai_username=%s resolved_user=%s",
                persona_key or "none", ai_username, user.username,
            )

        if ai_display:
            _assign_human_display_name(user, ai_display)

        return user, None

    # ── Case 2: legacy 'author' field (get-or-create for compat) ─────────
    if legacy_author and legacy_author != "elimu_ai_worker":
        user = _get_or_create_ai_user(legacy_author)
        logger.info(
            "AI persona resolved via legacy author field: author=%s resolved_user=%s",
            legacy_author, user.username,
        )
        return user, None

    # ── Case 3: fallback ──────────────────────────────────────────────────
    user = _default_ai_user()
    logger.info("AI persona: no persona supplied, using fallback user=%s", user.username)
    return user, None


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
        "title":          "...",
        "body":           "...",
        "category":       "...",       # slug or name
        "ai_generated":   true,
        "persona_key":    "student_03",
        "ai_username":    "kevin_kamau",
        "ai_display_name":"Kevin Kamau",
        "ai_role":        "Student",
        "author":         "..."        # legacy fallback
    }

    Supports Idempotency-Key header.
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    title    = (data.get("title") or "").strip()
    body     = (data.get("body")  or "").strip()
    cat_hint = (data.get("category") or "").strip()

    if not title or not body:
        return JsonResponse({"error": "title and body are required"}, status=400)

    valid, reason = _validate_ai_publication_payload("discussion", data, title=title, body=body)
    if not valid:
        return JsonResponse({"error": "Generated content failed validation", "reason": reason}, status=422)

    # ── Resolve persona → Django User ─────────────────────────────────────
    author, err = _resolve_ai_persona_user(data)
    if err:
        return err

    # ── Idempotency ────────────────────────────────────────────────────────
    idem_key = (
        request.headers.get("Idempotency-Key")
        or request.META.get("HTTP_IDEMPOTENCY_KEY")
        or str(data.get("idempotency_key", "") or "").strip()
        or None
    )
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
                "created":  False,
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

    # ── Build slug ─────────────────────────────────────────────────────────
    if idem_key:
        slug = _idem_slug(idem_key)
        n = 1
        base_slug = slug
        while Thread.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{n}"
            n += 1
    else:
        slug = _unique_thread_slug(title)

    # ── Create thread + opening post ───────────────────────────────────────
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

    logger.info(
        "AI discussion created: '%s' in %s by %s persona_key=%s",
        title, category.name, author.username, data.get("persona_key", "none"),
    )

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
        "thread_id":      123,
        "content":        "...",
        "ai_generated":   true,
        "persona_key":    "student_03",        # DigitalOcean persona key
        "ai_username":    "kevin_kamau",       # maps to existing Django User
        "ai_display_name":"Kevin Kamau",       # for diagnostics only
        "ai_role":        "Student",           # for diagnostics only
        "author":         "..."                # legacy fallback (older worker versions)
    }

    Supports Idempotency-Key header.
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    thread_id = data.get("thread_id")
    content   = (data.get("content") or "").strip()

    if not thread_id or not content:
        return JsonResponse({"error": "thread_id and content are required"}, status=400)

    valid, reason = _validate_ai_publication_payload("answer", data, title="", body=content)
    if not valid:
        return JsonResponse({"error": "Generated content failed validation", "reason": reason}, status=422)

    # ── Resolve persona → Django User ─────────────────────────────────────
    author, err = _resolve_ai_persona_user(data)
    if err:
        return err

    # ── Idempotency — check header first, body field as fallback ─────────
    idem_key = (
        request.headers.get("Idempotency-Key")
        or request.META.get("HTTP_IDEMPOTENCY_KEY")
        or str(data.get("idempotency_key", "") or "").strip()
        or None
    )
    if idem_key:
        digest = hashlib.sha256(idem_key.encode()).hexdigest()[:24]
        existing = Post.objects.filter(
            thread_id=thread_id,
            content__startswith=f"[idem:{digest}]",
        ).first()
        if existing:
            # Return clean content (strip the idem prefix for the caller)
            clean = existing.content
            if clean.startswith(f"[idem:{digest}]\n"):
                clean = clean[len(f"[idem:{digest}]\n"):]
            return JsonResponse({
                "id":        existing.id,
                "thread_id": existing.thread_id,
                "author":    existing.author.username,
                "content":   clean,
                "created":   False,
            }, status=200)
        content_to_save = f"[idem:{digest}]\n{content}"
    else:
        content_to_save = content
        digest = None

    # ── Find thread ────────────────────────────────────────────────────────
    try:
        thread = Thread.objects.get(id=thread_id)
    except Thread.DoesNotExist:
        return JsonResponse({"error": f"Thread {thread_id} not found"}, status=404)

    post = Post.objects.create(
        thread=thread,
        author=author,
        content=content_to_save,
    )

    # Strip the idempotency prefix from the content stored in DB
    # so it's invisible to users, but still findable on retry via startswith
    # NOTE: we do NOT strip it from DB — the prefix stays as the idempotency marker.
    # It is stripped only in the API response so the caller sees clean content.

    logger.info(
        "AI answer posted: thread=%s author=%s persona_key=%s",
        thread_id, author.username, data.get("persona_key", "none"),
    )

    return JsonResponse({
        "id":        post.id,
        "thread_id": thread.id,
        "author":    author.username,
        "content":   content,        # return clean content (without idem prefix)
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


# ---------------------------------------------------------------------------
# GET /api/ai/forum/recent-posts/
# Replaces ai_api/views.py recent_posts — same contract, same auth
# ---------------------------------------------------------------------------

@_auth_required
def forum_recent_posts(request):
    """
    GET /api/ai/forum/recent-posts/
    Query params: hours (default 1, max 24)
    Returns posts created within the last N hours.
    """
    try:
        hours = max(1, min(int(request.GET.get("hours", 1)), 24))
    except ValueError:
        hours = 1

    cutoff = timezone.now() - timezone.timedelta(hours=hours)
    posts = (
        Post.objects.filter(created_at__gte=cutoff)
        .select_related("thread", "author")
        .order_by("-created_at")
    )
    results = [
        {
            "id":         p.id,
            "thread_id":  p.thread_id,
            "content":    p.content if not p.content.startswith("[idem:") else p.content[p.content.index("]\n") + 2:],
            "author":     p.author.username,
            "created_at": p.created_at.isoformat(),
        }
        for p in posts
    ]
    return JsonResponse({"results": results, "count": len(results), "hours": hours})


# ---------------------------------------------------------------------------
# GET /api/ai/forum/active/
# Replaces ai_api/views.py active_threads — same contract, same auth
# ---------------------------------------------------------------------------

@_auth_required
def forum_active(request):
    """
    GET /api/ai/forum/active/
    Query params: min_posts (2), max_posts (29), limit (20)
    Returns active threads with post count in range.
    """
    try:
        min_posts = max(1, int(request.GET.get("min_posts", 2)))
        max_posts = max(min_posts, min(int(request.GET.get("max_posts", 29)), 1000))
        limit     = max(1, min(int(request.GET.get("limit", 20)), 100))
    except ValueError:
        min_posts, max_posts, limit = 2, 29, 20

    threads = (
        Thread.objects.select_related("category", "author")
        .prefetch_related("posts__author")
        .order_by("-created_at")
    )
    results = []
    for thread in threads:
        posts = list(thread.posts.all())
        pc = len(posts)
        if pc < min_posts or pc > max_posts:
            continue
        latest = posts[-1] if posts else None
        results.append({
            "id":         thread.id,
            "thread_id":  thread.id,
            "title":      thread.title,
            "slug":       thread.slug,
            "category":   thread.category.name if thread.category else "",
            "author":     thread.author.username,
            "created_at": thread.created_at.isoformat(),
            "post_count": pc,
            "latest_post": {
                "id":         latest.id,
                "content":    latest.content[:200],
                "author":     latest.author.username,
                "created_at": latest.created_at.isoformat(),
            } if latest else None,
        })
        if len(results) >= limit:
            break
    return JsonResponse({"results": results, "count": len(results)})
