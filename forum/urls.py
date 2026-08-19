from django.urls import path
from .views import forum_home, category_detail, thread_detail, thread_create

urlpatterns = [
    path('', forum_home, name='forum_home'),
    path('forum/<slug:slug>/', category_detail, name='category'),
    path('forum/<slug:slug>/new/', thread_create, name='thread_create'),
    path('thread/<slug:slug>/', thread_detail, name='thread'),
    
]