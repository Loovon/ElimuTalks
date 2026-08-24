import sys, pathlib
sys.path.insert(0, r'C:\Users\Lootus\MyAgent')

errors = []

def ok(name, cond, detail=""):
    if cond:
        print(f"  OK   {name}")
    else:
        print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))
        errors.append(name)

# 1. community_tasks imports
try:
    from elimu_ai.community_tasks import (
        select_thread_by_priority, select_role_lru,
        select_persona_for_role, task_main_persona_community,
        MAIN_ROLES, _get_post_count,
    )
    ok("community_tasks imports", True)
    ok("MAIN_ROLES", set(MAIN_ROLES) == {"parent","teacher","student"}, str(MAIN_ROLES))
except Exception as e:
    ok("community_tasks imports", False, str(e))

# 2. Priority ordering
try:
    threads = [
        {"id":1,"title":"A","post_count":17,"created_at":"2026-01-01"},
        {"id":2,"title":"B","post_count":5, "created_at":"2026-01-02"},
        {"id":3,"title":"C","post_count":2, "created_at":"2026-01-03"},
        {"id":4,"title":"D","post_count":2, "created_at":"2026-01-01"},  # same posts, older
    ]
    sel = select_thread_by_priority(threads)
    ok("Priority: fewest posts first (2 posts)", _get_post_count(sel) == 2, str(_get_post_count(sel)))
    ok("Priority: oldest when equal (D before C)", sel["id"] == 4, f"got id={sel['id']}")

    # Only 1 thread
    single = select_thread_by_priority([{"id":99,"title":"X","post_count":5}])
    ok("Priority: single thread works", single["id"] == 99)

    # Empty
    empty = select_thread_by_priority([])
    ok("Priority: empty returns None", empty is None)
except Exception as e:
    ok("Priority ordering", False, str(e))

# 3. answer._get_post_count
try:
    from elimu_ai.tools.answer import _get_post_count as gpc
    ok("_get_post_count: post_count",  gpc({"post_count":1}) == 1)
    ok("_get_post_count: posts_count", gpc({"posts_count":3}) == 3)
    ok("_get_post_count: posts list",  gpc({"posts":[1,2,4]}) == 3)
    ok("_get_post_count: empty",       gpc({}) == 0)
    ok("_get_post_count: num_posts",   gpc({"num_posts":7}) == 7)
except Exception as e:
    ok("answer._get_post_count", False, str(e))

# 4. Scheduler patches
try:
    src = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_ai\scheduler.py").read_text(encoding="utf-8", errors="replace")
    ok("scheduler: task_main_persona_community defined", "def task_main_persona_community" in src)
    ok("scheduler: select_thread_by_priority used",       "select_thread_by_priority" in src)
    ok("scheduler: SCHEDULER_MAIN_PERSONA_INTERVAL used", "SCHEDULER_MAIN_PERSONA_INTERVAL" in src)
    ok("scheduler: main_persona_community registered",    '"main_persona_community"' in src)
    ok("scheduler: random.choice removed from continuation",
       "random.choice(valid_threads)" not in src, "random.choice still present")
except Exception as e:
    ok("scheduler patches", False, str(e))

# 5. Diagnostic file
diag = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_ai\diagnostics\community_flow.py")
ok("diagnostics/community_flow.py exists", diag.exists())
ok("diagnostics/community_flow.py has run()", diag.exists() and "def run()" in diag.read_text())

# 6. Config
cfg = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_ai\config.py").read_text()
ok("config: SCHEDULER_MAIN_PERSONA_INTERVAL", "SCHEDULER_MAIN_PERSONA_INTERVAL" in cfg)

print()
if errors:
    print(f"FAILURES ({len(errors)}):")
    for e in errors: print(f"  - {e}")
    import sys; sys.exit(1)
else:
    print("ALL CHECKS PASSED")
