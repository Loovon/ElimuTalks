from django.contrib.sitemaps import Sitemap
from forum.models import Category, Thread
from blog.models import Article

class CategorySitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.6

    def items(self):
        return Category.objects.all()

    def lastmod(self, obj):
        return None


class ThreadSitemap(Sitemap):
    changefreq = 'daily'
    priority = 0.8

    def items(self):
        return Thread.objects.all()

    def lastmod(self, obj):
        return obj.created_at

class ArticleSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        return Article.objects.all()

    def lastmod(self, obj):
        return obj.created_at