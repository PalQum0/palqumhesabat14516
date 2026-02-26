from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from suppliers.models import Supplier


class SuppliersAuthProtectionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester",
            password="StrongPass123!",
        )
        self.supplier = Supplier.objects.create(
            name="Acme",
            email="acme@example.com",
        )

    def test_anonymous_is_redirected_from_supplier_pages(self):
        urls = [
            reverse("suppliers:supplier_list"),
            reverse("suppliers:index"),
            reverse("suppliers:supplier_create"),
            reverse("suppliers:supplier_detail", kwargs={"pk": self.supplier.pk}),
            reverse("suppliers:api_list"),
            reverse("suppliers:api_search"),
            reverse("suppliers:api_stats"),
            reverse("suppliers:validate_email"),
            reverse("suppliers:validate_sku"),
        ]

        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, msg=f"Expected redirect for {url}")
            self.assertIn(reverse("accounts:login"), response.url)

    def test_authenticated_user_can_access_supplier_list(self):
        self.client.login(username="tester", password="StrongPass123!")
        response = self.client.get(reverse("suppliers:supplier_list"))
        self.assertEqual(response.status_code, 200)
