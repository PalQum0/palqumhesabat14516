from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from suppliers.models import Supplier
from inventory.models import Item, StockMovement, SalePriceCategory


class InventoryProductCardTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="inv_user", email="inv@example.com", password="pass1234")
        self.user.user_permissions.add(
            Permission.objects.get(codename="change_item", content_type__app_label="inventory")
        )
        self.client.login(username="inv_user", password="pass1234")

        self.supplier = Supplier.objects.create(name="Supp 1", email="supp1@example.com")
        self.item = Item.objects.create(
            name="Test Product",
            sku="PRD-100",
            barcode="1234567890123",
            category="Electronics",
            quantity=12,
            min_stock=4,
            unit="piece",
            cost_price="30.00",
            price="50.00",
            supplier=self.supplier,
            is_active=True,
        )

    def test_item_detail_contains_product_card_fields(self):
        response = self.client.get(reverse("inventory:item_detail", args=[self.item.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "1234567890123")
        self.assertContains(response, "Electronics")
        self.assertContains(response, "Minimum Stock")

    def test_validate_barcode_endpoint(self):
        response = self.client.get(reverse("inventory:validate_barcode"), {"barcode": "1234567890123"})
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"exists": True})

        response = self.client.get(reverse("inventory:validate_barcode"), {"barcode": "000000"})
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"exists": False})

    def test_update_stock_creates_movement(self):
        response = self.client.post(
            reverse("inventory:update_stock", args=[self.item.id]),
            {"amount": "-2", "reason": "Sale"},
        )
        self.assertEqual(response.status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 10)
        self.assertTrue(StockMovement.objects.filter(item=self.item, change=-2, reason="Sale").exists())

    def test_inventory_definitions_pages_load(self):
        urls = [
            "inventory:inventory_definitions",
            "inventory:sale_price_categories",
            "inventory:inventory_settings",
            "inventory:stock_count_match",
            "inventory:opening_stock_balances",
            "inventory:adjust_zero_cost_prices",
            "inventory:adjust_sale_prices",
            "inventory:sale_price_adjustment_voucher",
        ]
        for name in urls:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200)

    def test_sale_price_category_create(self):
        response = self.client.post(
            reverse("inventory:sale_price_categories"),
            {"name": "Retail A", "markup_percent": "10.00", "is_active": "on"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(SalePriceCategory.objects.filter(name="Retail A").exists())
