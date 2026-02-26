from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from accounting.models import JournalEntry
from customers.models import Customer
from inventory.models import Item, Unit, ItemUnitConversion
from orders.models import Order, OrderItem
from suppliers.models import Supplier


class OrderStockRulesTests(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(
            name="Test Customer",
            email="customer@example.com",
        )
        self.supplier = Supplier.objects.create(
            name="Test Supplier",
            email="supplier@example.com",
        )
        self.item = Item.objects.create(
            name="Widget",
            sku="W-100",
            quantity=10,
            price="5.00",
            supplier=self.supplier,
        )
        self.piece, _ = Unit.objects.get_or_create(name="Piece", defaults={"symbol": "pc", "is_active": True})
        self.carton, _ = Unit.objects.get_or_create(name="Carton", defaults={"symbol": "ctn", "is_active": True})
        self.item.base_unit = self.piece
        self.item.save(update_fields=["base_unit", "updated_at"])
        ItemUnitConversion.objects.create(item=self.item, unit=self.carton, factor=14)

    def test_sale_completion_reduces_stock(self):
        order = Order.objects.create(
            order_type="SALE",
            customer=self.customer,
            status="PENDING",
        )
        OrderItem.objects.create(order=order, item=self.item, quantity=3, price="5.00")

        order.status = "COMPLETED"
        order.save()
        self.item.refresh_from_db()

        self.assertEqual(self.item.quantity, 7)

    def test_purchase_completion_increases_stock(self):
        order = Order.objects.create(
            order_type="PURCHASE",
            supplier=self.supplier,
            status="PENDING",
        )
        OrderItem.objects.create(order=order, item=self.item, quantity=4, price="5.00")

        order.status = "COMPLETED"
        order.save()
        self.item.refresh_from_db()

        self.assertEqual(self.item.quantity, 14)

    def test_cannot_complete_sale_when_stock_is_insufficient(self):
        order = Order.objects.create(
            order_type="SALE",
            customer=self.customer,
            status="PENDING",
        )
        OrderItem.objects.create(order=order, item=self.item, quantity=99, price="5.00")

        order.status = "COMPLETED"
        with self.assertRaises(ValidationError):
            order.save()
        self.item.refresh_from_db()

        self.assertEqual(self.item.quantity, 10)

    def test_completed_order_status_cannot_be_changed(self):
        order = Order.objects.create(
            order_type="PURCHASE",
            supplier=self.supplier,
            status="PENDING",
        )
        OrderItem.objects.create(order=order, item=self.item, quantity=1, price="5.00")

        order.status = "COMPLETED"
        order.save()

        order.status = "PENDING"
        with self.assertRaises(ValidationError):
            order.save()

    def test_sale_completion_creates_balanced_journal_entry(self):
        order = Order.objects.create(
            order_type="SALE",
            customer=self.customer,
            status="PENDING",
        )
        OrderItem.objects.create(order=order, item=self.item, quantity=2, price="5.00")

        order.status = "COMPLETED"
        order.save()

        entry = JournalEntry.objects.get(source_order=order)
        self.assertEqual(entry.reference, f"ORD-{order.id}")
        self.assertTrue(entry.is_balanced())
        self.assertEqual(entry.lines.count(), 2)

    def test_purchase_completion_creates_balanced_journal_entry(self):
        order = Order.objects.create(
            order_type="PURCHASE",
            supplier=self.supplier,
            status="PENDING",
        )
        OrderItem.objects.create(order=order, item=self.item, quantity=3, price="5.00")

        order.status = "COMPLETED"
        order.save()

        entry = JournalEntry.objects.get(source_order=order)
        self.assertTrue(entry.is_balanced())
        self.assertEqual(entry.lines.count(), 2)

    def test_sale_completion_with_unit_conversion_reduces_stock_by_base_qty(self):
        self.item.quantity = 40
        self.item.save(update_fields=["quantity", "updated_at"])
        order = Order.objects.create(order_type="SALE", customer=self.customer, status="PENDING")
        OrderItem.objects.create(order=order, item=self.item, unit=self.carton, quantity=2, price="5.00")

        order.status = "COMPLETED"
        order.save()
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 12)  # 40 - (2 * 14)

    def test_purchase_completion_with_unit_conversion_increases_stock_by_base_qty(self):
        order = Order.objects.create(order_type="PURCHASE", supplier=self.supplier, status="PENDING")
        OrderItem.objects.create(order=order, item=self.item, unit=self.carton, quantity=2, price="5.00")

        order.status = "COMPLETED"
        order.save()
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 38)  # 10 + (2 * 14)


class OrdersAuthProtectionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester_orders",
            password="StrongPass123!",
        )

    def test_anonymous_is_redirected_from_orders_pages(self):
        urls = [
            reverse("orders:order_list"),
            reverse("orders:index"),
            reverse("orders:order_create"),
            reverse("orders:order_report"),
            reverse("orders:search_items"),
        ]

        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, msg=f"Expected redirect for {url}")
            self.assertIn(reverse("accounts:login"), response.url)

    def test_authenticated_user_can_access_orders_list(self):
        self.client.login(username="tester_orders", password="StrongPass123!")
        response = self.client.get(reverse("orders:order_list"))
        self.assertEqual(response.status_code, 200)

    def test_order_create_post_works_without_status_field(self):
        supplier = Supplier.objects.create(name="S1", email="s1@example.com")
        customer = Customer.objects.create(name="C1", email="c1@example.com")
        item = Item.objects.create(
            name="Item One",
            sku="ITEM-ONE",
            quantity=10,
            price="12.00",
            supplier=supplier,
        )

        self.client.login(username="tester_orders", password="StrongPass123!")
        payload = {
            "order_type": "SALE",
            "customer": str(customer.id),
            "supplier": "",
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": "0",
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
            "items-0-item": str(item.id),
            "items-0-unit": "",
            "items-0-quantity": "2",
            "items-0-price": "12.00",
            "items-0-DELETE": "",
        }

        response = self.client.post(reverse("orders:order_create"), data=payload)
        self.assertEqual(response.status_code, 302)
        created = Order.objects.latest("id")
        self.assertEqual(created.status, "PENDING")
        self.assertEqual(created.order_type, "SALE")

    def test_search_items_returns_only_active_items(self):
        supplier = Supplier.objects.create(name="S2", email="s2@example.com")
        Item.objects.create(
            name="Active Item",
            sku="ACTIVE-ITEM",
            quantity=5,
            price="9.00",
            supplier=supplier,
            is_active=True,
        )
        Item.objects.create(
            name="Inactive Item",
            sku="INACTIVE-ITEM",
            quantity=5,
            price="9.00",
            supplier=supplier,
            is_active=False,
        )

        self.client.login(username="tester_orders", password="StrongPass123!")
        response = self.client.get(reverse("orders:search_items"), {"q": "Item"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        names = [x["name"] for x in payload]
        self.assertIn("Active Item", names)
        self.assertNotIn("Inactive Item", names)
