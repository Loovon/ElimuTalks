from django.db import models


class AIError(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    module = models.CharField(max_length=100)

    function = models.CharField(max_length=100)

    question = models.TextField(blank=True)

    error_type = models.CharField(max_length=200)

    traceback = models.TextField()

    probable_cause = models.TextField(blank=True)

    suggested_fix = models.TextField(blank=True)

    resolved = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.error_type} ({self.module})"


class UnknownQuestion(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    question = models.TextField(unique=True)

    frequency = models.PositiveIntegerField(default=1)

    handled = models.BooleanField(default=False)

    def __str__(self):
        return self.question[:80]


class AIRequest(models.Model):

    created_at = models.DateTimeField(auto_now_add=True)

    question = models.TextField()

    persona = models.CharField(max_length=40)

    response_time = models.FloatField(default=0)

    library_hits = models.IntegerField(default=0)

    forum_hits = models.IntegerField(default=0)

    success = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.persona} | {self.created_at}"
