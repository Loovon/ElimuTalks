from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("forum.urls")),
    path("users/", include("users.urls")),
    path("blog/", include("blog.urls")),

    # /ai/ask/ — serves the base.html chat widget (thin proxy to DigitalOcean)
    path("ai/", include("elimu_ai.urls")),

    # /api/ai/ — consumed by the DigitalOcean Elimu AI worker
    # /api/ai/ — consumed by the DigitalOcean Elimu AI worker
    path("api/ai/", include("ai_api.urls")),
]

from django.contrib.sitemaps.views import sitemap
from .sitemap import CategorySitemap, ThreadSitemap, ArticleSitemap

sitemaps = {
    "categories": CategorySitemap,
    "threads":    ThreadSitemap,
    "articles":   ArticleSitemap,
}

urlpatterns += [
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path(
        "robots.txt",
        TemplateView.as_view(template_name="robots.txt", content_type="text/plain"),
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
