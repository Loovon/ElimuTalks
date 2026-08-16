from django.urls import path
from config.views import ai_ask

# /ai/ask/ — thin proxy to the DigitalOcean AI service
# No local AI processing. All reasoning is on DigitalOcean.
urlpatterns = [
    path("ask/", ai_ask, name="elimu_ai_ask"),
]
