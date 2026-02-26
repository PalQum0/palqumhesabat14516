from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from customers.models import Customer, CustomerCategory, CustomerLevel, CustomerCardType


class CustomerDefinitionsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="cust_defs", password="pass12345")
        self.client.login(username="cust_defs", password="pass12345")
        self.customer = Customer.objects.create(name="Demo Customer", email="demo@example.com")

    def test_definitions_page_loads(self):
        response = self.client.get(reverse("customers:customer_definitions"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Customer Definitions")

    def test_create_category_level_card_type(self):
        self.client.post(reverse("customers:customer_categories"), {"name": "Retail", "description": "", "is_active": "on"})
        self.client.post(reverse("customers:customer_levels"), {"name": "Gold", "priority": 1, "description": "", "is_active": "on"})
        self.client.post(reverse("customers:customer_card_types"), {"name": "Gold Card", "discount_percent": "5.00", "is_active": "on"})
        self.assertTrue(CustomerCategory.objects.filter(name="Retail").exists())
        self.assertTrue(CustomerLevel.objects.filter(name="Gold").exists())
        self.assertTrue(CustomerCardType.objects.filter(name="Gold Card").exists())
