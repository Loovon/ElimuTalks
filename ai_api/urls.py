from django.urls import path

from .views import moderation_check, recent_posts

urlpatterns = [
    path("moderation/check/", moderation_check, name="ai-moderation-check"),
    path("forum/recent-posts/", recent_posts, name="ai-recent-posts"),
]