from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse


class AuthenticationViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='existinguser',
            email='existing@example.com',
            password='testpass123'
        )

    def test_register_view_get(self):
        response = self.client.get('/users/register/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'users/register.html')

    def test_register_user_success(self):
        response = self.client.post(
            '/users/register/',
            {
                'username': 'newuser',
                'email': 'newuser@example.com',
                'password1': 'SecurePass123!',
                'password2': 'SecurePass123!',
            },
            follow=True
        )
        self.assertEqual(response.status_code, 200)
        new_user = User.objects.get(username='newuser')
        self.assertIsNotNone(new_user)
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_register_duplicate_email_fails(self):
        response = self.client.post(
            '/users/register/',
            {
                'username': 'anotheruser',
                'email': 'existing@example.com',
                'password1': 'SecurePass123!',
                'password2': 'SecurePass123!',
            }
        )
        self.assertEqual(response.status_code, 200)
        form = response.context.get('form')
        self.assertIsNotNone(form)
        self.assertTrue('email' in form.errors)

    def test_login_view_get(self):
        response = self.client.get('/users/login/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'users/login.html')

    def test_login_user_success(self):
        response = self.client.post(
            '/users/login/',
            {
                'username': 'existinguser',
                'password': 'testpass123',
            },
            follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_login_incorrect_password(self):
        response = self.client.post(
            '/users/login/',
            {
                'username': 'existinguser',
                'password': 'wrongpassword',
            }
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_logout_user(self):
        self.client.login(username='existinguser', password='testpass123')
        response = self.client.get('/users/logout/', follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_login_redirects_to_forum_home(self):
        response = self.client.post(
            '/users/login/',
            {
                'username': 'existinguser',
                'password': 'testpass123',
            },
            follow=True
        )
        self.assertRedirects(response, '/')
