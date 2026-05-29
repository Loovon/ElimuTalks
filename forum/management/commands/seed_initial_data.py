from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils.text import slugify
from forum.models import Category, Thread, Post
from blog.models import Article

User = get_user_model()

CATEGORY_NAMES = [
    'KCSE',
    'CBC',
    'Revision',
    'Teachers',
    'Parents',
]

SEED_ARTICLES = [
    {
        'title': 'KCSE Revision Roadmap',
        'content': 'A step-by-step guide for KCSE learners to prepare with consistent study habits, past papers, and content review.',
    },
    {
        'title': 'CBC Classroom Strategies',
        'content': 'Practical tips for teachers and parents to support learners through the Competency-Based Curriculum.',
    },
    {
        'title': 'Exam Study Planner',
        'content': 'Create a productive revision plan with subject blocks, weekly goals, and peer review sessions.',
    },
]

SEED_THREADS = [
    {
        'category': 'KCSE',
        'title': 'Best resources for KCSE Maths',
        'content': 'Share links and book recommendations for KCSE Maths past papers and topic notes.',
    },
    {
        'category': 'CBC',
        'title': 'How to prepare learners for CBC assessments',
        'content': 'What strategies help learners build competencies for CBC performance tasks and reflections?',
    },
    {
        'category': 'Teachers',
        'title': 'Classroom management for active learning',
        'content': 'Tips for keeping learners engaged while covering the syllabus through group work and stations.',
    },
]

class Command(BaseCommand):
    help = 'Seed initial data for ElimuTalks: categories, users, threads, posts, and articles.'

    def handle(self, *args, **options):
        admin, created = User.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@elimutalks.local', 'is_staff': True, 'is_superuser': True}
        )
        if created:
            admin.set_password('adminpass123')
            admin.save()
            self.stdout.write(self.style.SUCCESS('Created admin user (username: admin, password: adminpass123)'))
        else:
            self.stdout.write(self.style.NOTICE('Admin user already exists.'))

        student, _ = User.objects.get_or_create(
            username='student1',
            defaults={'email': 'student1@elimutalks.local'}
        )
        teacher, _ = User.objects.get_or_create(
            username='teacher1',
            defaults={'email': 'teacher1@elimutalks.local'}
        )

        categories = []
        for name in CATEGORY_NAMES:
            category, _ = Category.objects.get_or_create(name=name, defaults={'slug': slugify(name)})
            categories.append(category)
        self.stdout.write(self.style.SUCCESS('Seeded categories.'))

        for thread_data in SEED_THREADS:
            category = Category.objects.get(name=thread_data['category'])
            title = thread_data['title']
            slug = slugify(title)
            thread, created = Thread.objects.get_or_create(
                slug=slug,
                defaults={
                    'category': category,
                    'title': title,
                    'author': student,
                }
            )
            if created:
                Post.objects.create(thread=thread, author=student, content=thread_data['content'])
        self.stdout.write(self.style.SUCCESS('Seeded forum threads and posts.'))

        for article_data in SEED_ARTICLES:
            title = article_data['title']
            slug = slugify(title)
            Article.objects.get_or_create(
                slug=slug,
                defaults={
                    'title': title,
                    'author': teacher,
                    'content': article_data['content'],
                }
            )
        self.stdout.write(self.style.SUCCESS('Seeded blog articles.'))

        self.stdout.write(self.style.SUCCESS('Initial data seeded successfully.'))
