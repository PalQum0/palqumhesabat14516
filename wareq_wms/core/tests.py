from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class CoreDashboardAccessTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="core_user",
            password="StrongPass123!",
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("core:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_dashboard_renders_for_authenticated_user(self):
        self.client.login(username="core_user", password="StrongPass123!")
        response = self.client.get(reverse("core:dashboard"))
        self.assertEqual(response.status_code, 200)
