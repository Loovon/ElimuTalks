import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase

from forum.models import Category, Post, Thread


class AIPersonaAuthorTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.category = Category.objects.create(name="KCSE", slug="kcse")
        self.auth_patch = patch("api.views._AI_SHARED_SECRET", "test-secret")
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)

    def post_json(self, path, payload, **extra):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-secret",
            secure=True,
            **extra,
        )

    def discussion_payload(self, username):
        return {
            "title": "A persona discussion",
            "body": "A useful opening post.",
            "category": "kcse",
            "persona_key": "student_03",
            "ai_username": username,
            "ai_display_name": "Kevin Kamau",
            "ai_role": "Student",
        }

    def test_new_persona_is_created_and_authors_discussion(self):
        response = self.post_json(
            "/api/ai/forum/discussions/",
            self.discussion_payload("brand_new_persona"),
        )

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="brand_new_persona")
        thread = Thread.objects.get(title="A persona discussion")
        opening_post = thread.posts.get()

        self.assertTrue(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(thread.author, user)
        self.assertEqual(opening_post.author, user)

    def test_existing_persona_is_reused_without_overwriting_password(self):
        user = User.objects.create_user(
            username="existing_persona",
            password="keep-this-password",
            email="existing@example.com",
        )
        password_hash = user.password

        response = self.post_json(
            "/api/ai/forum/discussions/",
            self.discussion_payload("existing_persona"),
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.filter(username="existing_persona").count(), 1)
        user.refresh_from_db()
        self.assertEqual(user.password, password_hash)
        self.assertEqual(user.email, "existing@example.com")

    def test_answer_uses_supplied_persona_as_post_author(self):
        thread_author = User.objects.create_user(username="human_author", password="pass")
        thread = Thread.objects.create(
            title="Question",
            slug="question",
            category=self.category,
            author=thread_author,
        )
        Post.objects.create(thread=thread, author=thread_author, content="Question content")

        response = self.post_json(
            "/api/ai/forum/answers/",
            {
                "thread_id": thread.id,
                "content": "This is a useful answer.",
                "persona_key": "student_03",
                "ai_username": "answer_persona",
                "ai_display_name": "Kevin Kamau",
                "ai_role": "Student",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(thread.posts.order_by("-id").first().author.username, "answer_persona")

    def test_invalid_ai_failure_text_is_rejected_before_forum_creation(self):
        response = self.post_json(
            "/api/ai/forum/discussions/",
            {
                "title": "Should not create",
                "body": "Elimu AI could not generate a response right now. Please try again in a moment.",
                "category": "kcse",
                "persona_key": "student_03",
                "ai_username": "error_persona",
                "ai_display_name": "Grace Wanjiku",
                "ai_role": "Student",
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertFalse(Thread.objects.filter(title="Should not create").exists())
        self.assertFalse(Post.objects.filter(content__icontains="could not generate a response").exists())

    def test_ai_display_name_is_saved_for_public_ui(self):
        self.post_json(
            "/api/ai/forum/discussions/",
            self.discussion_payload("named_display_persona"),
        )

        user = User.objects.get(username="named_display_persona")
        self.assertEqual(user.get_full_name(), "Kevin Kamau")

    def test_unauthenticated_persona_creation_is_rejected(self):
        response = self.client.post(
            "/api/ai/forum/discussions/",
            data=json.dumps(self.discussion_payload("blocked_persona")),
            content_type="application/json",
            secure=True,
        )

        self.assertEqual(response.status_code, 401)
        self.assertFalse(User.objects.filter(username="blocked_persona").exists())