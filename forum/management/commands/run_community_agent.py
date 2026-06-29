# forum/management/commands/run_community_agent.py
#
# Runs the full ElimuTalks community simulation:
#   1. Auto-answers threads that are > 3 hours old with no reply
#   2. Auto-generates new forum threads using persona names
#   3. Auto-generates blog articles from teacher personas
#
# Each action uses a randomly selected, contextually appropriate persona
# so the community feels natural and alive.
#
# Usage:
#   python manage.py run_community_agent             # run once
#   python manage.py run_community_agent --loop      # every 20 min
#   python manage.py run_community_agent --articles  # also generate articles

import sys
import os
import time
import random

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta

_AGENT_ROOT = r"C:\Users\Lootus\MyAgent"
if _AGENT_ROOT not in sys.path:
    sys.path.insert(0, _AGENT_ROOT)

# Shared markdown stripper — same function used by the template filter
from blog.templatetags.elimu_tags import strip_markdown as _strip_md

def _clean_and_enrich(text, topic="", grade=None, subject=None):
    """
    Clean LLM output and inject real catalog links.
    - Strips all markdown link syntax [text](url) -> just the text
    - Strips any invented URLs that aren't elimulibrary.com
    - Injects real catalog links at the end
    """
    import re as _re
    from urllib.parse import quote

    # Remove markdown links: [text](url) -> text
    text = _re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    # Remove bare invented URLs that aren't elimulibrary.com
    text = _re.sub(
        r'https?://(?!(?:www\.)?elimulibrary\.com)\S+',
        '',
        text
    )
    # Clean up double spaces/newlines left behind
    text = _re.sub(r' {2,}', ' ', text)
    text = _re.sub(r'\n{3,}', '\n\n', text)
    text = _strip_md(text).strip()

    # Inject real catalog links
    try:
        from elimu_ai.catalog_search import search_catalog, catalog_available
        if catalog_available() and (topic or subject):
            results = search_catalog(
                grade=grade,
                subject=subject,
                keyword=topic or subject,
                max_results=3
            )
            doc_results = [r for r in results if "/site/document/" in r.get("url", "")]
            if doc_results:
                lines = ["\n\nRelated materials on Elimu Library:"]
                for i, r in enumerate(doc_results, 1):
                    lines.append(f"{i}. {r['title'].title()}")
                    lines.append(f"   Price: {r.get('price') or 'KES 100'}")
                    lines.append(f"   {r['url']}")
                lines.append("")
                lines.append(f"Pay via M-Pesa Till 323253: https://www.elimulibrary.com/pay/")
                text += "\n".join(lines)
    except Exception:
        # If catalog fails, add a search link
        if topic:
            text += f"\n\nSearch Elimu Library: https://www.elimulibrary.com/?s={quote(topic)}"

    return text



User = get_user_model()

# ── Persona registry — 36 members ─────────────────────────────────────────────
# (username, display_name, role, level, personality_hint)
PERSONAS = [
    # ECDE (P=2, T=1)
    ("mama_zawadi",   "Mama Zawadi",    "parent",  "ECDE",
     "Warm, nurturing mother of a toddler. Asks practical questions about early learning."),
    ("baba_kipchoge", "Baba Kipchoge",  "parent",  "ECDE",
     "Supportive father, sometimes confused by CBC. Shares relatable parenting struggles."),
    ("ms_nafula",     "Ms. Nafula",     "teacher", "ECDE",
     "Experienced Early Childhood teacher. Gives nurturing, play-based learning advice."),

    # Grade 1–3 (P=2, T=1)
    ("mama_baraka",   "Mama Baraka",    "parent",  "Grade 1-3",
     "Enthusiastic mother who monitors homework closely. Loves sharing tips with other parents."),
    ("baba_shukrani", "Baba Shukrani",  "parent",  "Grade 1-3",
     "Quiet but thoughtful father. Asks brief, specific questions about literacy."),
    ("mr_otieno",     "Mr. Otieno",     "teacher", "Grade 1-3",
     "Passionate lower primary teacher. Posts about reading and number work activities."),

    # Grade 4–6 (P=3, T=2)
    ("mama_amani",    "Mama Amani",     "parent",  "Grade 4-6",
     "Organised mother who tracks CBC portfolios carefully. Asks about assessments."),
    ("baba_imani",    "Baba Imani",     "parent",  "Grade 4-6",
     "Practical father, skeptical of CBC. Asks for comparison with old system."),
    ("mama_neema",    "Mama Neema",     "parent",  "Grade 4-6",
     "Friendly mother who engages warmly with teachers on the forum."),
    ("mr_kariuki",    "Mr. Kariuki",    "teacher", "Grade 4-6",
     "Middle primary teacher who loves creative teaching strategies. Very active poster."),
    ("ms_chebet",     "Ms. Chebet",     "teacher", "Grade 4-6",
     "Science-focused teacher in the Rift Valley. Posts about hands-on experiments."),

    # Grade 7–9 (P=4, T=3, S=1)
    ("mama_furaha",   "Mama Furaha",    "parent",  "Grade 7-9",
     "Concerned mother as child approaches Junior Secondary. Asks about subject choices."),
    ("baba_tumaini",  "Baba Tumaini",   "parent",  "Grade 7-9",
     "Father who works in Mombasa. Monitors child remotely. Asks about online resources."),
    ("mama_rehema",   "Mama Rehema",    "parent",  "Grade 7-9",
     "PTA chair. Bridges gap between school and home. Very collaborative tone."),
    ("baba_sifuna",   "Baba Sifuna",    "parent",  "Grade 7-9",
     "Farmer from Western Kenya. Practical questions about school fees and materials."),
    ("mr_njuguna",    "Mr. Njuguna",    "teacher", "Grade 7-9",
     "Mathematics teacher. Posts step-by-step problem solutions. Encourages learners."),
    ("ms_auma",       "Ms. Auma",       "teacher", "Grade 7-9",
     "English and Literature teacher. Posts about creative writing and oral skills."),
    ("mr_mwenda",     "Mr. Mwenda",     "teacher", "Grade 7-9",
     "Science teacher who bridges CBC integrated science with real-world examples."),
    ("jayden_kimani", "Jayden",         "student", "Grade 7-9",
     "Grade 9 student. Curious, sometimes anxious about JSS transition. Asks peers."),

    # Grade 10–12 (P=5, T=5, S=3)
    ("mama_stacy",    "Mama Stacy",     "parent",  "Grade 10-12",
     "Mother of Form 4 student. Deeply invested in KCSE preparation. Very active."),
    ("baba_caleb",    "Baba Caleb",     "parent",  "Grade 10-12",
     "Father who attended Alliance. High expectations. Posts about university pathways."),
    ("mama_faith",    "Mama Faith",     "parent",  "Grade 10-12",
     "Single mother working hard. Asks about bursaries and scholarships."),
    ("baba_victor",   "Baba Victor",    "parent",  "Grade 10-12",
     "Teacher-turned-parent. Bridges both perspectives with insight."),
    ("mama_linet",    "Mama Linet",     "parent",  "Grade 10-12",
     "Mother in diaspora. Follows ElimuTalks for updates on Kenyan curriculum."),
    ("mr_kiptoo",     "Mr. Kiptoo",     "teacher", "Grade 10-12",
     "Form 4 Chemistry teacher from Eldoret. Posts detailed organic chemistry notes."),
    ("ms_nduta",      "Ms. Nduta",      "teacher", "Grade 10-12",
     "History and Government teacher. Posts about essay technique and source analysis."),
    ("mr_abdi",       "Mr. Abdi",       "teacher", "Grade 10-12",
     "Mathematics teacher from Garissa. Posts about algebra and calculus problem sets."),
    ("ms_moraa",      "Ms. Moraa",      "teacher", "Grade 10-12",
     "Biology teacher from Kisii. Posts about life science and KCSE past paper tips."),
    ("mr_wafula",     "Mr. Wafula",     "teacher", "Grade 10-12",
     "Physics teacher. Practical, methodical. Posts about experiment and theory balance."),
    ("ivy_muthoni",   "Ivy",            "student", "Grade 10-12",
     "Form 3 student from Thika. Hardworking, asks specific questions about Chemistry."),
    ("brian_silas",   "Brian",          "student", "Grade 10-12",
     "Form 4 student. Shares timetables, asks for Maths help. Encourages peers."),
    ("cynthia_aoko",  "Cynthia",        "student", "Grade 10-12",
     "Form 2 student. Creative, asks about English and Literature essays."),

    # Moderators (3)
    ("mod_kiprotich", "Kiprotich",      "moderator",       "Moderator",
     "Community moderator. Professional tone. Guides discussions, merges duplicates."),
    ("mod_wambua",    "Wambua",         "moderator",       "Moderator",
     "Forum moderator. Welcomes new members, flags off-topic content politely."),
    ("mod_adhiambo",  "Adhiambo",       "moderator",       "Moderator",
     "Active moderator. Posts weekly discussion starters and highlights top threads."),

    # Senior Moderator (1)
    ("senior_mod",    "ElimuTalks Team","senior_moderator","Senior Moderator",
     "Official ElimuTalks voice. Announces features, responds to complaints, pins resources."),
]

assert len(PERSONAS) == 36

# Category → topic pools for auto-generated threads
TOPIC_POOLS = {
    "kcse": [
        "How do I tackle KCSE Biology Essay questions?",
        "Best approach for KCSE Chemistry Paper 3 practicals",
        "KCSE History: how to score in source analysis questions",
        "Physics Paper 2 — which topics are highest marks?",
        "Kiswahili Insha — common mistakes and how to avoid them",
        "How many past papers should I do before KCSE?",
        "KCSE Mathematics Paper 1 vs Paper 2 — how to split revision time",
        "CRE: how to quote scripture effectively in essays",
        "Business Studies Paper 2 — common student errors",
        "Geography fieldwork reports — what examiners want to see",
    ],
    "cbc": [
        "CBC Grade 8 Science projects — ideas and resources",
        "How to explain CBC grading to grandparents",
        "Portfolio assessment — what should parents include?",
        "Junior Secondary transition — what parents need to know",
        "CBC Competency-Based Assessment — a teacher's perspective",
        "Digital literacy for Grade 5 learners — practical classroom ideas",
        "How much homework is appropriate for CBC Grade 3?",
        "Creative arts strand in CBC — resources for rural schools",
        "CBC learner profile — how teachers assess character",
    ],
    "revision": [
        "Share your KCSE revision timetable — let's compare",
        "Spaced repetition for humanities subjects — practical tips",
        "Study groups vs solo revision — what works better?",
        "How to stay motivated in the last month before KCSE",
        "Active recall techniques for science definitions",
        "Revision notes vs textbooks — which to prioritise",
        "How to use past papers effectively without copying answers",
        "Managing exam anxiety — techniques that actually work",
    ],
    "teachers": [
        "Managing a class of 55 learners under CBC — what works?",
        "Continuous assessment without marking every weekend",
        "Using phones productively in the classroom",
        "Peer marking — how to train learners to do it well",
        "Differentiated instruction in mixed-ability classes",
        "CPD resources for Kenyan teachers — recommendations",
        "How to write a compelling CBC lesson plan",
        "Student motivation in Form 3 — strategies that work",
    ],
    "parents": [
        "Screen time limits for teenagers doing KCSE — share your rules",
        "Private tutor vs study group — what has worked for your child?",
        "How to support a child who hates reading",
        "School fees bursaries — how to apply and what to expect",
        "Boarding vs day school for Form 1 — which is better?",
        "How to talk to your child about exam results without causing stress",
        "CBC school visits — what should parents look for?",
        "Balancing chores and school work for secondary learners",
    ],
}

# Article topic pools for teacher personas
ARTICLE_TOPICS = [
    ("KCSE", "mr_kiptoo",   "How to Master KCSE Chemistry Organic Reactions"),
    ("KCSE", "mr_abdi",     "KCSE Mathematics: The 10 Most Tested Calculus Concepts"),
    ("KCSE", "ms_moraa",    "KCSE Biology: A Complete Guide to Genetics Questions"),
    ("KCSE", "ms_nduta",    "History and Government: Scoring Full Marks in Paper 2 Essays"),
    ("KCSE", "mr_wafula",   "Physics Practicals: What Every KCSE Candidate Must Know"),
    ("CBC",  "ms_chebet",   "Hands-On Science Experiments for Grade 5 CBC Classes"),
    ("CBC",  "mr_kariuki",  "Creative Teaching Strategies for CBC Lower Primary"),
    ("CBC",  "mr_mwenda",   "Integrated Science: Connecting Topics Across Biology, Chemistry and Physics"),
    ("CBC",  "ms_auma",     "Oral Communication in CBC: Activities for Grade 7-9"),
    ("Rev",  "mr_njuguna",  "Step-by-Step: Solving KCSE Algebra and Quadratic Equations"),
    ("Rev",  "mr_otieno",   "Building a Reading Culture from Grade 1"),
    ("Gen",  "senior_mod",  "Welcome to ElimuTalks: Your Guide to the Community"),
]


def _get_persona_user(username):
    try:
        return User.objects.get(username=username)
    except User.DoesNotExist:
        u = User.objects.create_user(
            username=username,
            email=f"{username}@elimutalks.ai",
            password=None,
        )
        u.set_unusable_password()
        u.save()
        return u


def _unique_slug(title):
    from django.utils.text import slugify
    from forum.models import Thread
    slug = base = slugify(title)
    counter = 1
    while Thread.objects.filter(slug=slug).exists():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


def _unique_article_slug(title):
    from django.utils.text import slugify
    from blog.models import Article
    slug = base = slugify(title)
    counter = 1
    while Article.objects.filter(slug=slug).exists():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


def _ollama_generate(system_prompt, user_prompt):
    from ollama import chat
    try:
        r = chat(
            model="qwen2.5-coder:7b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ]
        )
        return r["message"]["content"].strip()
    except Exception as e:
        return None


def _library_link(query):
    from urllib.parse import quote
    return "https://www.elimulibrary.com/?s=" + quote(query)


def auto_answer_unanswered(stdout, style):
    """
    Find threads > 3 hours old with only the opening post, answer with a
    contextually appropriate persona.
    """
    from forum.models import Thread, Post

    cutoff = timezone.now() - timedelta(hours=3)
    threads = Thread.objects.filter(created_at__lt=cutoff)
    answered = 0

    for thread in threads:
        if thread.posts.count() != 1:
            continue  # skip already-answered or empty threads

        # Pick a persona appropriate to the category
        cat_slug = thread.category.slug
        candidates = [
            p for p in PERSONAS
            if p[2] in ("teacher", "moderator", "senior_moderator")
        ]
        persona_data = random.choice(candidates)
        username, display_name, role, level, personality = persona_data

        system_p = (
            f"You are {display_name}, a {role} on ElimuTalks ({level} level).\n"
            f"Personality: {personality}\n\n"
            "You ONLY reference Elimu Library content. "
            "End every answer with the Elimu Library search link for this topic. "
            "Keep it conversational — you are posting in a community forum, not writing an essay. "
            "2-4 short paragraphs maximum."
        )
        user_p = (
            f"Someone posted this in the {thread.category.name} forum:\n\n"
            f"Title: {thread.title}\n\n"
            f"First post:\n{thread.posts.first().content}\n\n"
            f"Write a helpful, natural reply as {display_name}.\n"
            f"End with: {_library_link(thread.title)}"
        )

        answer = _ollama_generate(system_p, user_p)
        if not answer:
            continue

        # Strip markdown + inject real catalog links
        answer = _clean_and_enrich(
            answer,
            topic=thread.title,
            grade=None,
            subject=None,
        )

        if "elimulibrary.com" not in answer:
            answer += f"\n\n📚 More resources: {_library_link(thread.title)}"
        if "elimulibrary.com" in answer and "/pay/" not in answer:
            answer += "\n💳 Full notes via M-Pesa: https://www.elimulibrary.com/pay/"

        ai_user = _get_persona_user(username)
        Post.objects.create(thread=thread, author=ai_user, content=answer)
        answered += 1
        stdout.write(style.SUCCESS(f"  ✓ {display_name} replied to: {thread.title[:55]}"))

    return answered


def auto_create_threads(stdout, style, count=2):
    """
    Generate `count` new threads distributed across categories using random personas.
    """
    from forum.models import Thread, Post, Category

    created = 0
    categories = list(Category.objects.all())
    if not categories:
        return 0

    for _ in range(count):
        category = random.choice(categories)
        cat_slug = category.slug
        topics = TOPIC_POOLS.get(cat_slug, TOPIC_POOLS["revision"])
        title = random.choice(topics)

        # Avoid duplicate titles
        from django.utils.text import slugify
        if Thread.objects.filter(slug=slugify(title)).exists():
            continue

        # Pick a parent or student persona for organic feel
        candidates = [p for p in PERSONAS if p[2] in ("parent", "student")]
        persona_data = random.choice(candidates)
        username, display_name, role, level, personality = persona_data

        system_p = (
            f"You are {display_name}, a {role} on ElimuTalks ({level} level).\n"
            f"Personality: {personality}\n\n"
            "Write a genuine, conversational first post for a school community forum. "
            "Sound like a real person — not a robot. "
            "2-3 paragraphs. Ask the community a specific question. "
            "Do NOT sound promotional."
        )
        user_p = f"Write an opening post for a thread titled: '{title}'\nForum category: {category.name}"

        body = _ollama_generate(system_p, user_p)
        if not body:
            continue

        # Strip markdown + inject catalog links
        body = _clean_and_enrich(
            body,
            topic=title,
            grade=None,
            subject=None,
        )

        ai_user = _get_persona_user(username)

        # Backdate to a random time in the past 3–21 days so it looks organic
        past_time = timezone.now() - timedelta(
            seconds=random.randint(3 * 3600, 21 * 86400)
        )

        thread = Thread.objects.create(
            title=title,
            slug=_unique_slug(title),
            category=category,
            author=ai_user,
        )
        # Override auto_now_add via update()
        Thread.objects.filter(pk=thread.pk).update(created_at=past_time)
        thread.refresh_from_db()

        post = Post.objects.create(thread=thread, author=ai_user, content=body)
        # Post timestamp: a few minutes to hours after thread creation
        post_offset = random.randint(300, 7200)
        Post.objects.filter(pk=post.pk).update(
            created_at=past_time + timedelta(seconds=post_offset)
        )

        created += 1
        stdout.write(style.SUCCESS(f"  ✓ New thread by {display_name}: {title[:55]}"))

    return created


def auto_create_articles(stdout, style, count=1):
    """
    Generate `count` new blog articles from teacher personas.
    """
    from blog.models import Article

    created = 0
    remaining = [t for t in ARTICLE_TOPICS if not Article.objects.filter(
        slug=_unique_article_slug(t[2]).split('-')[0]  # rough check
    ).exists()]
    if not remaining:
        remaining = ARTICLE_TOPICS  # reset if all done

    for topic_data in random.sample(remaining, min(count, len(remaining))):
        _, author_username, title = topic_data
        from django.utils.text import slugify
        if Article.objects.filter(slug=slugify(title)).exists():
            continue

        author_persona = next((p for p in PERSONAS if p[0] == author_username), None)
        if not author_persona:
            continue
        username, display_name, role, level, personality = author_persona

        system_p = (
            f"You are {display_name}, a {role} writing for ElimuTalks ({level} level).\n"
            f"Personality: {personality}\n\n"
            "Write a detailed, helpful educational article for Kenyan learners and teachers. "
            "ONLY reference Elimu Library for further reading (https://www.elimulibrary.com). "
            "Structure: introduction, 4-6 body sections with clear headers, conclusion. "
            "Length: 500-800 words. Natural, authoritative, warm tone. "
            "End with: 'For comprehensive notes and past papers, visit https://www.elimulibrary.com'"
        )
        user_p = f"Write a full article titled: '{title}'"

        content = _ollama_generate(system_p, user_p)
        if not content:
            continue

        # Strip markdown + inject catalog links
        content = _clean_and_enrich(
            content,
            topic=title,
            subject=None,
        )

        if "elimulibrary.com" not in content:
            content += "\n\nFor comprehensive notes and past papers, visit https://www.elimulibrary.com"

        ai_user = _get_persona_user(username)
        Article.objects.create(
            title=title,
            slug=_unique_article_slug(title),
            author=ai_user,
            content=content,
        )
        created += 1
        stdout.write(style.SUCCESS(f"  ✓ Article by {display_name}: {title[:55]}"))

    return created


class Command(BaseCommand):
    help = (
        "Run ElimuTalks community agent: auto-answer threads, create new threads, "
        "generate articles. Uses 36 real Kenyan persona identities."
    )

    def add_arguments(self, parser):
        parser.add_argument("--loop",     action="store_true",
                            help="Run continuously (every --interval seconds).")
        parser.add_argument("--interval", type=int, default=1200,
                            help="Seconds between runs in loop mode (default 1200 = 20min).")
        parser.add_argument("--articles", action="store_true",
                            help="Also generate blog articles each cycle.")
        parser.add_argument("--threads",  type=int, default=2,
                            help="Number of new threads to create per cycle (default 2).")

    def handle(self, *args, **options):
        if options["loop"]:
            self.stdout.write(self.style.SUCCESS(
                f"Community agent running every {options['interval']}s. Ctrl+C to stop."
            ))
            try:
                while True:
                    try:
                        self._cycle(options)
                    except KeyboardInterrupt:
                        raise
                    except Exception as exc:
                        self.stderr.write(self.style.ERROR(f"Cycle error: {exc}"))
                    time.sleep(options["interval"])
            except KeyboardInterrupt:
                self.stdout.write(self.style.WARNING("\nStopped by user."))
        else:
            self._cycle(options)

    def _cycle(self, options):
        self.stdout.write(self.style.NOTICE("── Community agent cycle ──"))

        n = auto_answer_unanswered(self.stdout, self.style)
        self.stdout.write(self.style.SUCCESS(f"Answered {n} unanswered thread(s)."))

        n = auto_create_threads(self.stdout, self.style, count=options["threads"])
        self.stdout.write(self.style.SUCCESS(f"Created {n} new thread(s)."))

        if options.get("articles"):
            n = auto_create_articles(self.stdout, self.style, count=1)
            self.stdout.write(self.style.SUCCESS(f"Generated {n} article(s)."))

        self.stdout.write(self.style.SUCCESS("── Cycle complete ──\n"))
