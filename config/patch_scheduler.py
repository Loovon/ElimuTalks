"""
Patches scheduler.py:
1. Replace random.choice in _try_continue_existing_thread with priority ordering
2. Add task_main_persona_community function
3. Add SCHEDULER_MAIN_PERSONA_INTERVAL to config
4. Register new job in start_scheduler
Run: python config/patch_scheduler.py
"""
import pathlib, re

sched = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_ai\scheduler.py")
src = sched.read_text(encoding="utf-8")

# ── Fix 1: Replace random.choice with priority ordering in _try_continue ──────
OLD_CONTINUE = '''        # Find an eligible thread using randomised selection so the scheduler
        # does not always continue the same thread.
        # Filter first for validity, then sample randomly from that set.
        valid_threads = [
            t for t in threads
            if t.get("id") and t.get("title", "").strip()
        ]

        if not valid_threads:
            return None

        # Random choice within eligible threads — avoids stickiness
        import random as _random
        selected_thread = _random.choice(valid_threads)'''

NEW_CONTINUE = '''        # Deterministic priority ordering — fewest posts first
        # This prevents repeatedly continuing the same high-post thread
        # while lower-reply threads are ignored.
        valid_threads = [
            t for t in threads
            if t.get("id") and t.get("title", "").strip()
        ]

        if not valid_threads:
            return None

        from elimu_ai.community_tasks import select_thread_by_priority
        selected_thread = select_thread_by_priority(valid_threads)
        if selected_thread is None:
            return None'''

if OLD_CONTINUE in src:
    src = src.replace(OLD_CONTINUE, NEW_CONTINUE)
    print("Fixed _try_continue_existing_thread: replaced random.choice with priority ordering")
else:
    print("WARNING: random.choice pattern not found exactly — trying regex")
    src = re.sub(
        r'# Random choice within eligible threads.*?selected_thread = _random\.choice\(valid_threads\)',
        'from elimu_ai.community_tasks import select_thread_by_priority\n        selected_thread = select_thread_by_priority(valid_threads)\n        if selected_thread is None:\n            return None',
        src,
        flags=re.DOTALL,
        count=1,
    )

# ── Fix 2: Add task_main_persona_community function ────────────────────────────
MAIN_PERSONA_TASK = '''

def task_main_persona_community() -> str:
    """
    Dedicated parent/teacher/student role rotation community task.
    Selects the least-recently-active role, then a named persona within it,
    then the lowest-reply eligible thread, and posts a reply.
    """
    try:
        from elimu_ai.community_tasks import task_main_persona_community as _task
        return _task()
    except Exception as exc:
        logger.error("task_main_persona_community: %s", exc)
        return f"Error: {exc}"

'''

# Insert after task_answer_unanswered function
insert_after = "def task_generate_discussions() -> str:"
if insert_after in src and "task_main_persona_community" not in src:
    src = src.replace(insert_after, MAIN_PERSONA_TASK + insert_after)
    print("Added task_main_persona_community function")
elif "task_main_persona_community" in src:
    print("task_main_persona_community already exists")
else:
    print("WARNING: could not find insertion point for task_main_persona_community")

sched.write_text(src, encoding="utf-8")
print(f"scheduler.py patched: {sched.stat().st_size} bytes")

# ── Fix 3: Add SCHEDULER_MAIN_PERSONA_INTERVAL to config.py ───────────────────
config = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_ai\config.py")
cfg_src = config.read_text(encoding="utf-8")

if "SCHEDULER_MAIN_PERSONA_INTERVAL" not in cfg_src:
    # Add after SCHEDULER_ARTICLE_INTERVAL
    old_cfg = "SCHEDULER_ARTICLE_INTERVAL: int = int(os.getenv(\"SCHEDULER_ARTICLE_INTERVAL\","
    new_cfg = (
        "# How often the main parent/teacher/student persona rotation runs (every 45 min)\n"
        "SCHEDULER_MAIN_PERSONA_INTERVAL: int = int(os.getenv(\"SCHEDULER_MAIN_PERSONA_INTERVAL\", \"2700\"))\n\n"
        + old_cfg
    )
    if old_cfg in cfg_src:
        cfg_src = cfg_src.replace(old_cfg, new_cfg, 1)
        config.write_text(cfg_src, encoding="utf-8")
        print("Added SCHEDULER_MAIN_PERSONA_INTERVAL to config.py")
    else:
        # Append at end of scheduler section
        old_end = "MAX_ARTICLES_PER_DAY: int = int(os.getenv(\"MAX_ARTICLES_PER_DAY\","
        if old_end in cfg_src:
            cfg_src = cfg_src.replace(
                old_end,
                "# How often the main parent/teacher/student persona rotation runs (every 45 min)\n"
                "SCHEDULER_MAIN_PERSONA_INTERVAL: int = int(os.getenv(\"SCHEDULER_MAIN_PERSONA_INTERVAL\", \"2700\"))\n\n"
                + old_end,
                1,
            )
            config.write_text(cfg_src, encoding="utf-8")
            print("Added SCHEDULER_MAIN_PERSONA_INTERVAL to config.py (alt location)")
        else:
            print("WARNING: could not add SCHEDULER_MAIN_PERSONA_INTERVAL — add manually")
else:
    print("SCHEDULER_MAIN_PERSONA_INTERVAL already in config.py")

# ── Fix 4: Register new job in start_scheduler ────────────────────────────────
sched_src = sched.read_text(encoding="utf-8")

# Find the start_scheduler function and add the new job
old_job_reg = "\"scheduler_self_heal\""
new_job_reg_addition = '''
    # Main persona rotation — parent/teacher/student role cycling
    _make_job(
        scheduler,
        task_main_persona_community,
        "main_persona_community",
        SCHEDULER_MAIN_PERSONA_INTERVAL,
        repo,
    )
'''

if "main_persona_community" not in sched_src:
    # Find a registration block to insert after
    insert_marker = "\"scheduler_self_heal\""
    if insert_marker in sched_src:
        # Find the closing paren of that _make_job call
        idx = sched_src.find(insert_marker)
        # Find the next complete _make_job call end
        end_idx = sched_src.find("\n    )\n", idx)
        if end_idx > 0:
            insert_pos = end_idx + 6  # after "    )\n"
            sched_src = sched_src[:insert_pos] + new_job_reg_addition + sched_src[insert_pos:]
            sched.write_text(sched_src, encoding="utf-8")
            print("Registered main_persona_community job in start_scheduler")
        else:
            print("WARNING: could not find insertion point for job registration")
    else:
        print("WARNING: scheduler_self_heal marker not found")
else:
    print("main_persona_community job already registered")

# ── Fix 5: Import SCHEDULER_MAIN_PERSONA_INTERVAL in scheduler.py ────────────
sched_src = sched.read_text(encoding="utf-8")
if "SCHEDULER_MAIN_PERSONA_INTERVAL" not in sched_src:
    old_import = "from elimu_ai.config import ("
    if old_import in sched_src:
        idx = sched_src.find(old_import)
        # Find the closing paren
        end = sched_src.find(")", idx)
        # Insert before the closing paren
        sched_src = sched_src[:end] + "    SCHEDULER_MAIN_PERSONA_INTERVAL,\n" + sched_src[end:]
        sched.write_text(sched_src, encoding="utf-8")
        print("Added SCHEDULER_MAIN_PERSONA_INTERVAL to scheduler.py imports")
else:
    print("SCHEDULER_MAIN_PERSONA_INTERVAL already imported in scheduler.py")

print("\nAll patches applied.")
