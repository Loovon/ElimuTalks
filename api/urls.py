"""
/api/ai/ URL routes consumed by the DigitalOcean Elimu AI worker.
This is the SINGLE authoritative routing for all /api/ai/ endpoints.
The old ai_api/ app is no longer mounted.
"""
from django.urls import path
from . import views

urlpatterns = [
    # Health
    path("health/",                 views.health,            name="ai_health"),

    # Forum — read
    path("forum/search/",           views.forum_search,      name="ai_forum_search"),
    path("forum/unanswered/",       views.forum_unanswered,  name="ai_forum_unanswered"),
    path("forum/recent-posts/",     views.forum_recent_posts,name="ai_forum_recent_posts"),
    path("forum/active/",           views.forum_active,      name="ai_forum_active"),

    # Forum — write (AI-generated content)
    path("forum/discussions/",      views.forum_discussions, name="ai_forum_discussions"),
    path("forum/answers/",          views.forum_answers,     name="ai_forum_answers"),

    # Moderation
    path("moderation/check/",       views.moderation_check,  name="ai_moderation_check"),

    # Catalog status
    path("catalog/status/",         views.catalog_status,    name="ai_catalog_status"),

    # Tasks (lightweight ack)
    path("tasks/",                  views.tasks_create,      name="ai_tasks_create"),
    path("tasks/<str:task_id>/",    views.tasks_get,         name="ai_tasks_get"),
]
