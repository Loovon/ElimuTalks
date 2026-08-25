from django.test import TestCase, Client
from django.test import override_settings
from django.contrib.auth.models import User
from .models import Category, Thread, Post


class ForumViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='testuser', password='testpass123')
        self.category = Category.objects.create(name='KCSE', slug='kcse')
        self.thread = Thread.objects.create(
            title='Test Thread',
            slug='test-thread',
            category=self.category,
            author=self.user,
        )
        self.post = Post.objects.create(
            thread=self.thread,
            author=self.user,
            content='Test post content',
        )

    def test_forum_home_status_200(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)

    def test_forum_home_contains_categories(self):
        response = self.client.get('/')
        self.assertIn(self.category, response.context['categories'])

    def test_category_detail_status_200(self):
        response = self.client.get(f'/forum/{self.category.slug}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forum/category.html')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_category_orders_threads_by_latest_post(self):
        newer_thread = Thread.objects.create(
            title='Newer Thread',
            slug='newer-thread',
            category=self.category,
            author=self.user,
        )
        Post.objects.create(
            thread=newer_thread,
            author=self.user,
            content='Newer opening post',
        )
        Post.objects.create(
            thread=self.thread,
            author=self.user,
            content='Latest reply on older thread',
        )

        response = self.client.get(f'/forum/{self.category.slug}/?activity-test=1')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['threads']), [self.thread, newer_thread])

    def test_thread_detail_status_200(self):
        response = self.client.get(f'/thread/{self.thread.slug}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forum/thread.html')

    def test_thread_detail_shows_posts(self):
        response = self.client.get(f'/thread/{self.thread.slug}/')
        self.assertIn(self.post, response.context['thread'].posts.all())

    def test_thread_create_requires_login(self):
        response = self.client.get(f'/forum/{self.category.slug}/new/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/users/login/', response.url)

    def test_thread_create_logged_in_status_200(self):
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(f'/forum/{self.category.slug}/new/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forum/new_thread.html')

    def test_create_thread_post(self):
        self.client.login(username='testuser', password='testpass123')
        response = self.client.post(
            f'/forum/{self.category.slug}/new/',
            {
                'title': 'New Test Thread',
                'initial_message': 'This is the initial post content.',
            },
            follow=True
        )
        self.assertEqual(response.status_code, 200)
        new_thread = Thread.objects.get(title='New Test Thread')
        self.assertIsNotNone(new_thread)
        self.assertEqual(new_thread.author, self.user)
        self.assertTrue(new_thread.posts.exists())

    def test_post_reply_requires_login(self):
        response = self.client.post(f'/thread/{self.thread.slug}/', {'content': 'Reply'})
        self.assertEqual(response.status_code, 302)

    def test_post_reply_authenticated(self):
        self.client.login(username='testuser', password='testpass123')
        response = self.client.post(
            f'/thread/{self.thread.slug}/',
            {'content': 'New reply'},
            follow=True
        )
        self.assertEqual(response.status_code, 200)
        new_post = Post.objects.latest('id')
        self.assertEqual(new_post.content, 'New reply')
        self.assertEqual(new_post.author, self.user)