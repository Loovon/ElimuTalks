from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import cache_page
from django.db.models import Max, Prefetch
from django.utils.text import slugify
from .models import Category, Thread, Post
from .forms import ThreadForm, PostForm
from blog.models import Article
from .moderation import moderate

def _build_unique_slug(title):
    base_slug = slugify(title)
    slug = base_slug
    counter = 1
    while Thread.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1
    return slug


@cache_page(60 * 5)
def forum_home(request):
    categories = Category.objects.order_by('name')
    featured_articles = Article.objects.select_related('author').order_by('-created_at')[:3]
    recent_threads = (
        Thread.objects.select_related('author', 'category')
        .annotate(last_activity=Max('posts__created_at'))
        .order_by('-last_activity', '-created_at')[:4]
    )
    return render(request, 'forum/home.html', {
        'categories': categories,
        'featured_articles': featured_articles,
        'recent_threads': recent_threads,
    })


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    threads = (
        Thread.objects.filter(category=category)
        .select_related('author')
        .annotate(last_activity=Max('posts__created_at'))
        .order_by('-last_activity', '-created_at')
    )
    return render(request, 'forum/category.html', {
        'category': category,
        'threads': threads
    })


@login_required
def thread_create(request, slug):
    category = get_object_or_404(Category, slug=slug)
    if request.method == 'POST':
        form = ThreadForm(request.POST)
        if form.is_valid():
            thread = form.save(commit=False)
            thread.category = category
            thread.author = request.user
            thread.slug = _build_unique_slug(thread.title)
            thread.save()
            Post.objects.create(
                thread=thread,
                author=request.user,
                content=form.cleaned_data['initial_message'],
            )
            return redirect('thread', slug=thread.slug)
    else:
        form = ThreadForm()
    return render(request, 'forum/new_thread.html', {'category': category, 'form': form})


def thread_detail(request, slug):
    thread = get_object_or_404(
        Thread.objects.select_related('author', 'category').prefetch_related(
            Prefetch('posts', queryset=Post.objects.select_related('author').prefetch_related('replies__author').order_by('-created_at'))
        ),
        slug=slug,
    )
    post_form = PostForm()
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f"/users/login/?next=/thread/{thread.slug}/")
        post_form = PostForm(request.POST)
        if post_form.is_valid():
            post = post_form.save(commit=False)
            post.thread = thread
            post.author = request.user
            # AI Moderation
            result = moderate(post.content, request.user)
            if not result["approved"]:
                return render(
                    request,
                    "forum/thread.html",
                    {
                        "thread": thread,
                        "post_form": post_form,
                        "moderation_error": result["reason"],
                    },
                )
            parent_id = request.POST.get('parent')
            if parent_id:
                try:
                    parent = Post.objects.get(id=parent_id, thread=thread)
                    post.parent = parent
                except Post.DoesNotExist:
                    pass
            post.save()
            return redirect('thread', slug=slug)

    return render(request, 'forum/thread.html', {'thread': thread, 'post_form': post_form})
