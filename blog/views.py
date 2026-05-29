from django.shortcuts import render, get_object_or_404
from .models import Article

def blog_home(request):
    articles = Article.objects.select_related('author').all()
    return render(request, 'blog/home.html', {'articles': articles})


def article_detail(request, slug):
    article = get_object_or_404(Article.objects.select_related('author'), slug=slug)
    return render(request, 'blog/article.html', {'article': article})