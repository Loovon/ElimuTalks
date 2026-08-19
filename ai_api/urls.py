from django.urls import path

from .views import moderation_check, recent_posts, unanswered_threads, active_threads, post_ai_answer

urlpatterns = [
    path("moderation/check/", moderation_check, name="ai-moderation-check"),
    path("forum/recent-posts/", recent_posts, name="ai-recent-posts"),
    path("forum/unanswered/", unanswered_threads, name="ai-unanswered-threads"),

    path("forum/active/", active_threads, name="ai-active-threads"),
    path("forum/answers/", post_ai_answer, name="ai-post-answer"),
]