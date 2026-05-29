from django.urls import path
from .views import blog_home, article_detail

urlpatterns = [
    path('', blog_home, name='blog_home'),
    path('<slug:slug>/', article_detail, name='article'),
]