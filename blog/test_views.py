from django.test import TestCase, Client
from django.contrib.auth.models import User
from .models import Article


class BlogViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='authoruser', password='testpass123')
        self.article = Article.objects.create(
            title='Test Article',
            slug='test-article',
            author=self.user,
            content='This is test article content about KCSE revision.',
        )

    def test_blog_home_status_200(self):
        response = self.client.get('/blog/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'blog/home.html')

    def test_blog_home_contains_articles(self):
        response = self.client.get('/blog/')
        self.assertIn(self.article, response.context['articles'])

    def test_article_detail_status_200(self):
        response = self.client.get(f'/blog/{self.article.slug}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'blog/article.html')

    def test_article_detail_shows_content(self):
        response = self.client.get(f'/blog/{self.article.slug}/')
        self.assertContains(response, self.article.title)
        self.assertContains(response, self.article.content)

    def test_article_model_get_absolute_url(self):
        url = self.article.get_absolute_url()
        self.assertEqual(url, f'/blog/{self.article.slug}/')
