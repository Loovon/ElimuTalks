# forum/management/commands/fix_ai_content.py
#
# Fixes AI-generated content already in the database:
#  1. Strips markdown (##, **, __, backticks) from Article.content and Post.content
#  2. Backdates AI-generated threads/posts to random times in the past 30 days
#     so they don't all show the same timestamp

import re
import random
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from blog.templatetags.elimu_tags import strip_markdown

User = get_user_model()


def random_past_time(max_days=30, min_hours=4):
    """Return a random datetime between min_hours and max_days ago."""
    delta_seconds = random.randint(min_hours * 3600, max_days * 86400)
    return timezone.now() - timedelta(seconds=delta_seconds)


class Command(BaseCommand):
    help = 'Fix AI-generated content: strip markdown and randomise timestamps.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true',
                            help='Preview changes without saving.')

    def handle(self, *args, **options):
        dry = options['dry_run']
        if dry:
            self.stdout.write(self.style.WARNING('DRY RUN — no changes saved.'))

        ai_users = User.objects.filter(email__endswith='@elimutalks.ai')
        ai_usernames = set(ai_users.values_list('username', flat=True))
        self.stdout.write(f'AI users found: {len(ai_usernames)}')

        # ── Fix Articles ──────────────────────────────────────────────────
        from blog.models import Article
        articles = Article.objects.all()
        art_fixed = 0
        for a in articles:
            original = a.content
            cleaned = strip_markdown(original)
            changed = (cleaned != original)
            if changed:
                if not dry:
                    a.content = cleaned
                    a.save(update_fields=['content'])
                art_fixed += 1
                self.stdout.write(
                    self.style.SUCCESS(f'  Article cleaned: {a.title[:55]}')
                )
        self.stdout.write(self.style.SUCCESS(f'Articles fixed: {art_fixed}/{articles.count()}'))

        # ── Fix Posts ─────────────────────────────────────────────────────
        from forum.models import Post, Thread
        posts = Post.objects.all()
        post_fixed = 0
        for p in posts:
            original = p.content
            cleaned = strip_markdown(original)
            if cleaned != original:
                if not dry:
                    p.content = cleaned
                    p.save(update_fields=['content'])
                post_fixed += 1
        self.stdout.write(self.style.SUCCESS(f'Posts fixed: {post_fixed}/{posts.count()}'))

        # ── Backdate AI threads ───────────────────────────────────────────
        ai_threads = Thread.objects.filter(
            author__email__endswith='@elimutalks.ai'
        )
        backdated_threads = 0
        for t in ai_threads:
            new_time = random_past_time(max_days=28, min_hours=6)
            if not dry:
                # Use update() to bypass auto_now
                Thread.objects.filter(pk=t.pk).update(created_at=new_time)
            backdated_threads += 1

        self.stdout.write(self.style.SUCCESS(
            f'Threads backdated: {backdated_threads}'
        ))

        # ── Backdate AI posts ─────────────────────────────────────────────
        ai_posts = Post.objects.filter(
            author__email__endswith='@elimutalks.ai'
        )
        backdated_posts = 0
        for p in ai_posts:
            # Post should be after its thread
            try:
                thread_time = p.thread.created_at
            except Exception:
                thread_time = timezone.now() - timedelta(days=14)
            # Random time between thread creation and now
            max_offset = max(1, int((timezone.now() - thread_time).total_seconds()))
            offset = random.randint(3600, max_offset)  # at least 1hr after thread
            new_time = thread_time + timedelta(seconds=offset)
            # Don't set it in the future
            if new_time > timezone.now():
                new_time = timezone.now() - timedelta(hours=random.randint(1, 12))
            if not dry:
                Post.objects.filter(pk=p.pk).update(created_at=new_time)
            backdated_posts += 1

        self.stdout.write(self.style.SUCCESS(
            f'Posts backdated: {backdated_posts}'
        ))

        if not dry:
            self.stdout.write(self.style.SUCCESS(
                '\n✓ All AI content cleaned and timestamps randomised.'
            ))
        else:
            self.stdout.write(self.style.WARNING(
                '\nDry run complete. Run without --dry-run to apply changes.'
            ))
