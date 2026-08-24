"""
Write all scheduler fixes to C:/Users/Lootus/MyAgent/elimu_ai/
Run: python config/write_scheduler_fixes.py
"""
import pathlib

BASE = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_ai")

# ── community_tasks.py — new module with all community task functions ──────────
COMMUNITY_TASKS = '''"""
elimu_ai/community_tasks.py

All autonomous community participation tasks.
Zero Django ORM. All forum operations go through HTTP.

Functions:
  select_thread_by_priority(threads)  — deterministic, fewest-posts-first
  task_main_persona_community()       — parent/teacher/student role rotation
  get_role_last_activity(repo, role)  — LRU role detection
  select_persona_for_role(repo, role) — named persona within a role
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# The three main community roles
MAIN_ROLES = ("parent", "teacher", "student")


# ---------------------------------------------------------------------------
# Thread prioritization
# ---------------------------------------------------------------------------

def _get_post_count(thread: Dict) -> int:
    """Robustly extract post count from a thread dict."""
    for field in ("post_count", "posts_count", "num_posts", "reply_count"):
        val = thread.get(field)
        if val is not None:
            try:
                return int(val)
            except (TypeError, ValueError):
                pass
    posts = thread.get("posts")
    if isinstance(posts, list):
        return len(posts)
    return 0


def _get_last_activity(thread: Dict) -> str:
    """Return a sortable timestamp string for the thread\'s last activity."""
    for field in ("last_activity", "latest_post_at", "updated_at", "created_at"):
        val = thread.get(field)
        if val:
            return str(val)
    lp = thread.get("latest_post")
    if isinstance(lp, dict):
        return str(lp.get("created_at", ""))
    return ""


def select_thread_by_priority(threads: List[Dict]) -> Optional[Dict]:
    """
    Select the highest-priority thread for continuation.

    Priority order (deterministic — no randomness):
      1. Lowest post count  (fewest replies first)
      2. Oldest last activity (least recently active)
      3. Oldest creation time

    This ensures Thread A (2 posts) is always chosen over Thread B (5 posts)
    and over Thread C (17 posts).

    Only uses randomness when candidates are genuinely equal on ALL criteria,
    which in practice should be extremely rare.
    """
    if not threads:
        return None

    valid = [t for t in threads if t.get("id") and t.get("title", "").strip()]
    if not valid:
        return None

    # Sort by (post_count ASC, last_activity ASC, created_at ASC)
    def sort_key(t: Dict):
        pc = _get_post_count(t)
        last = _get_last_activity(t)
        created = str(t.get("created_at", ""))
        return (pc, last, created)

    valid.sort(key=sort_key)

    selected = valid[0]
    logger.info(
        "community: thread priority selected id=%s title=%r post_count=%d",
        selected.get("id"), selected.get("title", "")[:60], _get_post_count(selected),
    )
    return selected


# ---------------------------------------------------------------------------
# Role rotation — LRU across parent / teacher / student
# ---------------------------------------------------------------------------

def get_role_last_activity(repo, role: str) -> Optional[float]:
    """
    Return seconds since any persona in this role last posted.
    Returns None if no activity recorded.
    """
    from elimu_ai.personas.named import get_personas_by_category
    personas = get_personas_by_category(role)
    if not personas:
        return None

    oldest: Optional[float] = None
    for p in personas:
        secs = repo.seconds_since_persona_last_posted_safe(p.key)
        if secs is None:
            # Never posted — treat as very old (highest priority)
            return float("inf")
        if oldest is None or secs > oldest:
            oldest = secs
    return oldest


def select_role_lru(repo) -> str:
    """
    Select the main role (parent/teacher/student) that has been least
    recently active. Uses LRU logic across all personas in each role.

    Returns one of: "parent", "teacher", "student"
    """
    role_activity: Dict[str, Optional[float]] = {}
    for role in MAIN_ROLES:
        role_activity[role] = get_role_last_activity(repo, role)

    logger.info(
        "community: role activity — parent=%.0fs teacher=%.0fs student=%.0fs",
        role_activity.get("parent") or 0,
        role_activity.get("teacher") or 0,
        role_activity.get("student") or 0,
    )

    # Sort by activity: None (never) → float("inf") → highest secs first
    def role_sort_key(role: str) -> float:
        v = role_activity.get(role)
        if v is None:
            return float("inf")
        return v

    selected = max(MAIN_ROLES, key=role_sort_key)
    logger.info("community: selected role=%s (least recently active)", selected)
    return selected


def select_persona_for_role(repo, role: str, persona_cooldown: int) -> Optional[Tuple[str, str]]:
    """
    Select the least-recently-used named persona within a role category.

    Returns (persona_key, display_name) or None if no eligible persona.
    """
    from elimu_ai.personas.named import get_personas_by_category

    personas = get_personas_by_category(role)
    if not personas:
        logger.warning("community: no personas found for role=%s", role)
        return None

    candidates = []
    for p in personas:
        secs = repo.seconds_since_persona_last_posted_safe(p.key)
        if secs is None:
            candidates.append((p, float("inf")))
        elif secs >= persona_cooldown:
            candidates.append((p, secs))

    if candidates:
        # Never-used personas first — but if multiple, pick oldest
        never_used = [c for c in candidates if c[1] == float("inf")]
        if never_used:
            import random as _r
            p = _r.choice(never_used)[0]
            logger.info(
                "community: first-time persona role=%s key=%s display=%s",
                role, p.key, p.display_name,
            )
            return p.key, p.display_name

        # LRU: pick the one with the highest elapsed time
        p, secs = max(candidates, key=lambda x: x[1])
        logger.info(
            "community: LRU persona role=%s key=%s display=%s secs_since=%.0f",
            role, p.key, p.display_name, secs,
        )
        return p.key, p.display_name

    # All on cooldown — pick the one that posted longest ago as fallback
    fallback = []
    for p in personas:
        secs = repo.seconds_since_persona_last_posted_safe(p.key)
        if secs is not None:
            fallback.append((p, secs))
    if fallback:
        p, secs = max(fallback, key=lambda x: x[1])
        logger.info(
            "community: all on cooldown fallback role=%s key=%s secs=%.0f",
            role, p.key, secs,
        )
        return p.key, p.display_name

    # Last resort: first persona in role
    p = personas[0]
    return p.key, p.display_name


# ---------------------------------------------------------------------------
# Main community task — parent/teacher/student rotation
# ---------------------------------------------------------------------------

def task_main_persona_community() -> str:
    """
    Dedicated parent/teacher/student rotation community task.

    Every run:
      1. Selects the ROLE (parent/teacher/student) that participated least recently.
      2. Selects the PERSONA within that role via LRU.
      3. Finds the lowest-reply eligible thread.
      4. Generates and posts a reply in persona voice.
      5. Logs role + persona + thread for observability.

    This is separate from task_generate_discussions which handles proactive
    thread creation. This task focuses purely on community participation.
    """
    from elimu_ai.config import (
        PERSONA_COOLDOWN,
        THREAD_MIN_POSTS_FOR_CONTINUATION,
        THREAD_GROWTH_TARGET,
    )

    repo = _get_repo()

    # Step 1: Select role via LRU
    role = select_role_lru(repo)

    # Step 2: Select persona within role
    persona_result = select_persona_for_role(repo, role, PERSONA_COOLDOWN)
    if not persona_result:
        logger.warning(
            "community: no eligible persona for role=%s — skipping", role
        )
        return f"skipped: no eligible persona for role={role}"

    persona_key, persona_display = persona_result

    logger.info(
        "community: action=participate role=%s persona=%s display=%s",
        role, persona_key, persona_display,
    )

    # Step 3: Find the thread with the fewest posts (priority ordering)
    from elimu_ai.tools.forum import get_active_threads_for_growth, get_unanswered_threads

    # First check for unanswered threads (post_count == 1)
    unanswered = get_unanswered_threads(cutoff_hours=6)
    unanswered_eligible = [
        t for t in unanswered
        if _get_post_count(t) == 1
    ]

    if unanswered_eligible:
        thread = select_thread_by_priority(unanswered_eligible)
        action = "answer_unanswered"
    else:
        # Fall back to lowest-reply active threads
        active = get_active_threads_for_growth(
            min_posts=THREAD_MIN_POSTS_FOR_CONTINUATION,
            max_posts=THREAD_GROWTH_TARGET - 1,
            limit=20,
        )
        thread = select_thread_by_priority(active)
        action = "participate"

    if not thread:
        logger.info(
            "community: no eligible thread for role=%s persona=%s — skipping",
            role, persona_key,
        )
        return f"skipped: no eligible thread for role={role} persona={persona_key}"

    thread_id    = thread.get("id")
    thread_title = thread.get("title", "")
    post_count   = _get_post_count(thread)

    logger.info(
        "community: action=%s thread=%d %r post_count=%d role=%s persona=%s",
        action, thread_id, thread_title[:60], post_count, role, persona_key,
    )

    # Step 4: Generate and post reply in persona voice
    result = _post_as_persona(
        thread_id=thread_id,
        thread_title=thread_title,
        persona_key=persona_key,
        persona_display=persona_display,
    )

    if result:
        # Log to proactive discussion history for LRU tracking
        try:
            repo.log_discussion(
                persona=persona_key,
                topic=thread_title,
                status="continued_existing_thread",
                thread_id=thread_id,
            )
        except Exception as log_exc:
            logger.warning("community: history logging failed: %s", log_exc)

        logger.info(
            "community: POSTED action=%s thread=%d persona=%s role=%s",
            action, thread_id, persona_key, role,
        )
        return (
            f"posted: action={action} thread={thread_id} "
            f"role={role} persona={persona_key} posts={post_count}"
        )
    else:
        logger.warning(
            "community: post failed action=%s thread=%d persona=%s",
            action, thread_id, persona_key,
        )
        return f"failed: action={action} thread={thread_id} persona={persona_key}"


def _get_repo():
    from elimu_ai.db.repositories import ProactiveDiscussionRepository
    return ProactiveDiscussionRepository()


def _post_as_persona(
    thread_id: int,
    thread_title: str,
    persona_key: str,
    persona_display: str,
) -> bool:
    """Generate and post a reply as the named persona."""
    from elimu_ai.tools.forum import post_moderated_reply
    from elimu_ai.gemini import generate as gemini_generate
    from elimu_ai.personas.named import get_persona
    import uuid

    persona = get_persona(persona_key)
    if persona is None:
        logger.error("community: unknown persona key=%r", persona_key)
        return False

    prompt = (
        f"{persona.voice}\\n\\n"
        f"Forum discussion title: {thread_title}\\n\\n"
        "Write a helpful, genuine reply to this discussion.\\n"
        "Rules:\\n"
        "- Plain text only, no Markdown.\\n"
        "- 2-4 sentences maximum.\\n"
        "- Sound like a real community member, not a robot.\\n"
        "- Add real value: answer a question, share an insight, or invite others.\\n"
        "- No greetings like \'Hello everyone\'."
    )

    ikey = f"main-persona-{thread_id}-{persona_key}-{uuid.uuid4().hex[:8]}"

    try:
        reply = gemini_generate(prompt)
        if not reply or reply.startswith("Elimu AI") or reply.startswith("Gemini error"):
            logger.warning("community: empty/invalid reply for persona=%s", persona_key)
            return False
        reply = reply.strip()
        if len(reply) < 20:
            return False

        return post_moderated_reply(
            thread_id=thread_id,
            content=reply,
            persona_name=persona_key,
            idempotency_key=ikey,
            persona_key=persona_key,
        )
    except Exception as exc:
        logger.error("community: _post_as_persona failed persona=%s: %s", persona_key, exc)
        return False
'''

(BASE / "community_tasks.py").write_text(COMMUNITY_TASKS, encoding="utf-8")
print(f"community_tasks.py written: {(BASE / 'community_tasks.py').stat().st_size} bytes")

# ── diagnostics/community_flow.py — safe diagnostic, no AI, no posting ────────
(BASE / "diagnostics").mkdir(exist_ok=True)
(BASE / "diagnostics" / "__init__.py").write_text("", encoding="utf-8")

DIAGNOSTIC = '''"""
elimu_ai/diagnostics/community_flow.py

Safe community flow diagnostic — NO AI generation, NO posting.

Run:
    python -m elimu_ai.diagnostics.community_flow

Shows exactly what the community scheduler would do without doing it.
"""

from __future__ import annotations

import logging
import sys

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)


def run() -> None:
    print()
    print("=" * 60)
    print("COMMUNITY FLOW DIAGNOSTIC")
    print("No AI generation. No posts created.")
    print("=" * 60)

    # ── 1. Unanswered threads ──────────────────────────────────────────────
    print()
    print("UNANSWERED THREADS (post_count == 1, cutoff 6h):")
    try:
        from elimu_ai.tools.forum import get_unanswered_threads
        from elimu_ai.community_tasks import _get_post_count, select_thread_by_priority

        unanswered = get_unanswered_threads(cutoff_hours=6)
        eligible_unanswered = [t for t in unanswered if _get_post_count(t) == 1]
        print(f"  API returned: {len(unanswered)} threads")
        print(f"  Eligible (post_count==1): {len(eligible_unanswered)}")
        for t in eligible_unanswered[:5]:
            print(f"    thread={t.get('id')} posts={_get_post_count(t)} {t.get('title','')[:55]!r}")
        if not eligible_unanswered:
            print("  (none)")
    except Exception as exc:
        print(f"  ERROR: {exc}")

    # ── 2. Active threads by priority ─────────────────────────────────────
    print()
    print("ACTIVE THREADS — sorted by post count (fewest first):")
    try:
        from elimu_ai.tools.forum import get_active_threads_for_growth
        from elimu_ai.community_tasks import _get_post_count, select_thread_by_priority
        from elimu_ai.config import THREAD_MIN_POSTS_FOR_CONTINUATION, THREAD_GROWTH_TARGET

        active = get_active_threads_for_growth(
            min_posts=THREAD_MIN_POSTS_FOR_CONTINUATION,
            max_posts=THREAD_GROWTH_TARGET - 1,
            limit=20,
        )
        active_sorted = sorted(active, key=lambda t: _get_post_count(t))
        print(f"  count={len(active_sorted)}")
        for t in active_sorted[:8]:
            print(
                f"    thread={t.get('id'):5} posts={_get_post_count(t):3} "
                f"title={t.get('title','')[:50]!r}"
            )
        if not active_sorted:
            print("  (none)")
        if active_sorted:
            priority = select_thread_by_priority(active_sorted)
            print(f"  SELECTED BY PRIORITY: thread={priority.get('id')} posts={_get_post_count(priority)} {priority.get('title','')[:50]!r}")
    except Exception as exc:
        print(f"  ERROR: {exc}")

    # ── 3. Role last activity ──────────────────────────────────────────────
    print()
    print("MAIN ROLE LAST ACTIVITY (parent/teacher/student):")
    try:
        from elimu_ai.db.repositories import ProactiveDiscussionRepository
        from elimu_ai.community_tasks import get_role_last_activity, select_role_lru, MAIN_ROLES

        repo = ProactiveDiscussionRepository()
        for role in MAIN_ROLES:
            secs = get_role_last_activity(repo, role)
            if secs is None:
                label = "never"
            elif secs == float("inf"):
                label = "never (some personas unused)"
            else:
                label = f"{secs:.0f}s ago ({secs/3600:.1f}h)"
            print(f"  {role:10} {label}")

        selected_role = select_role_lru(repo)
        print(f"  SELECTED ROLE: {selected_role}")
    except Exception as exc:
        print(f"  ERROR: {exc}")

    # ── 4. Candidate personas ──────────────────────────────────────────────
    print()
    print("CANDIDATE PERSONAS (for selected role):")
    try:
        from elimu_ai.db.repositories import ProactiveDiscussionRepository
        from elimu_ai.community_tasks import select_role_lru, select_persona_for_role
        from elimu_ai.personas.named import get_personas_by_category
        from elimu_ai.config import PERSONA_COOLDOWN

        repo = ProactiveDiscussionRepository()
        role = select_role_lru(repo)
        personas = get_personas_by_category(role)
        for p in personas:
            secs = repo.seconds_since_persona_last_posted_safe(p.key)
            on_cooldown = (secs is not None and secs < PERSONA_COOLDOWN)
            label = "never" if secs is None else f"{secs:.0f}s ago"
            cooldown_label = " [ON COOLDOWN]" if on_cooldown else ""
            print(f"  {p.key:15} {p.display_name:20} {label}{cooldown_label}")

        selected = select_persona_for_role(repo, role, PERSONA_COOLDOWN)
        if selected:
            print(f"  SELECTED PERSONA: {selected[0]} ({selected[1]})")
        else:
            print("  SELECTED PERSONA: none eligible")
    except Exception as exc:
        print(f"  ERROR: {exc}")

    # ── 5. Decision summary ────────────────────────────────────────────────
    print()
    print("DECISION SUMMARY:")
    try:
        from elimu_ai.tools.forum import get_unanswered_threads, get_active_threads_for_growth
        from elimu_ai.community_tasks import (
            _get_post_count, select_thread_by_priority,
            select_role_lru, select_persona_for_role, MAIN_ROLES
        )
        from elimu_ai.db.repositories import ProactiveDiscussionRepository
        from elimu_ai.config import (
            PERSONA_COOLDOWN,
            THREAD_MIN_POSTS_FOR_CONTINUATION,
            THREAD_GROWTH_TARGET,
        )

        repo = ProactiveDiscussionRepository()

        unanswered = get_unanswered_threads(cutoff_hours=6)
        eligible_unanswered = [t for t in unanswered if _get_post_count(t) == 1]

        if eligible_unanswered:
            thread = select_thread_by_priority(eligible_unanswered)
            decision = "ANSWER_UNANSWERED"
        else:
            active = get_active_threads_for_growth(
                min_posts=THREAD_MIN_POSTS_FOR_CONTINUATION,
                max_posts=THREAD_GROWTH_TARGET - 1,
                limit=20,
            )
            thread = select_thread_by_priority(active)
            decision = "PARTICIPATE" if thread else "NO_THREAD"

        role = select_role_lru(repo)
        persona = select_persona_for_role(repo, role, PERSONA_COOLDOWN)

        print(f"  Decision:   {decision}")
        if thread:
            print(f"  Thread:     id={thread.get('id')} posts={_get_post_count(thread)} {thread.get('title','')[:50]!r}")
        else:
            print("  Thread:     (none found)")
        print(f"  Role:       {role}")
        if persona:
            print(f"  Persona:    {persona[0]} ({persona[1]})")
        else:
            print("  Persona:    (none eligible)")
    except Exception as exc:
        print(f"  ERROR: {exc}")

    print()
    print("NO AI GENERATION PERFORMED")
    print("NO POSTS CREATED")
    print("=" * 60)


if __name__ == "__main__":
    run()
'''

(BASE / "diagnostics" / "community_flow.py").write_text(DIAGNOSTIC, encoding="utf-8")
print(f"diagnostics/community_flow.py written: {(BASE / 'diagnostics' / 'community_flow.py').stat().st_size} bytes")

print("\nAll files written.")
