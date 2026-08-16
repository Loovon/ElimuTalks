"""
/api/ai/ URL routes consumed by the DigitalOcean Elimu AI worker.
"""
from django.urls import path
from . import views

urlpatterns = [
    # Health
    path("health/",                views.health,           name="ai_health"),

    # Forum endpoints
    path("forum/search/",          views.forum_search,     name="ai_forum_search"),
    path("forum/unanswered/",      views.forum_unanswered, name="ai_forum_unanswered"),
    path("forum/discussions/",     views.forum_discussions,name="ai_forum_discussions"),
    path("forum/answers/",         views.forum_answers,    name="ai_forum_answers"),

    # Moderation
    path("moderation/check/",      views.moderation_check, name="ai_moderation_check"),

    # Catalog status
    path("catalog/status/",        views.catalog_status,   name="ai_catalog_status"),

    # Tasks (lightweight ack only)
    path("tasks/",                 views.tasks_create,     name="ai_tasks_create"),
    path("tasks/<str:task_id>/",   views.tasks_get,        name="ai_tasks_get"),
]
