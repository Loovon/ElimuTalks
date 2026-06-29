# forum/management/commands/run_scheduler.py
#
# Runs the Elimu AI scheduler: auto-answers threads that have had
# no replies for more than 12 hours using the Librarian persona.
#
# Usage:
#   python manage.py run_scheduler          # run once
#   python manage.py run_scheduler --loop   # run every 30 min (background)

import sys
import os
import time

from django.core.management.base import BaseCommand

# Ensure the agent package is on sys.path before importing
_AGENT_ROOT = r"C:\Users\Lootus\MyAgent"
if _AGENT_ROOT not in sys.path:
    sys.path.insert(0, _AGENT_ROOT)


class Command(BaseCommand):
    help = "Run Elimu AI scheduler: auto-answer unanswered forum threads."

    def add_arguments(self, parser):
        parser.add_argument(
            "--loop",
            action="store_true",
            help="Run continuously every 30 minutes instead of once.",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=1800,
            help="Seconds between runs when --loop is used (default: 1800 = 30 min).",
        )

    def handle(self, *args, **options):
        from elimu_ai.tools.answer import answer_unanswered_threads

        if options["loop"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Scheduler running in loop mode every {options['interval']}s. "
                    "Press Ctrl+C to stop."
                )
            )
            while True:
                self._run_once(answer_unanswered_threads)
                time.sleep(options["interval"])
        else:
            self._run_once(answer_unanswered_threads)

    def _run_once(self, fn):
        try:
            count = fn()
            if count:
                self.stdout.write(
                    self.style.SUCCESS(f"✓ Auto-answered {count} unanswered thread(s).")
                )
            else:
                self.stdout.write(self.style.NOTICE("No unanswered threads found."))
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"Scheduler error: {exc}"))
