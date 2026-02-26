from django.test import TestCase
from django.urls import reverse

from customers.models import Customer
from inventory.models import Item
from orders.models import Order, OrderItem
from suppliers.models import Supplier

from .models import ChartOfAccount, FinancialReceipt, JournalEntry, JournalLine, PaymentVoucher
from .services import post_financial_receipt, post_payment_voucher


class VoucherPostingTests(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name="Client One", email="client1@example.com")
        self.supplier = Supplier.objects.create(name="Supplier One", email="supplier1@example.com")

    def test_supplier_payment_voucher_posts_balanced_entry(self):
        voucher = PaymentVoucher.objects.create(
            party_type="SUPPLIER",
            supplier=self.supplier,
            amount="125.00",
            payment_method="CASH",
        )
        entry = post_payment_voucher(voucher)

        self.assertTrue(entry.is_balanced())
        self.assertEqual(entry.lines.count(), 2)
        self.assertEqual(voucher.journal_entry_id, entry.id)

    def test_customer_receipt_posts_balanced_entry(self):
        receipt = FinancialReceipt.objects.create(
            party_type="CUSTOMER",
            customer=self.customer,
            amount="250.00",
            receipt_method="BANK_TRANSFER",
        )
        entry = post_financial_receipt(receipt)

        self.assertTrue(entry.is_balanced())
        self.assertEqual(entry.lines.count(), 2)
        self.assertEqual(receipt.journal_entry_id, entry.id)


class ChartOfAccountsTests(TestCase):
    def test_current_balance_includes_opening_and_movements(self):
        account = ChartOfAccount.objects.create(
            code="1300",
            name="Test Asset",
            account_type="ASSET",
            opening_balance="100.00",
            opening_balance_type="DEBIT",
        )
        entry = JournalEntry.objects.create(reference="TST-1")
        JournalLine.objects.create(entry=entry, account=account, debit="25.00")
        JournalLine.objects.create(entry=entry, account=account, credit="10.00")

        self.assertEqual(float(account.current_balance), 115.0)


class StatementsAndAgingViewTests(TestCase):
    def setUp(self):
        self.user_password = "StrongPass123!"
        from django.contrib.auth import get_user_model

        self.user = get_user_model().objects.create_user(username="acct_user", password=self.user_password)
        self.customer = Customer.objects.create(name="Client Aging", email="aging_client@example.com")
        self.supplier = Supplier.objects.create(name="Supplier Aging", email="aging_supplier@example.com")
        self.item = Item.objects.create(
            name="Aging Item",
            sku="AGING-1",
            quantity=10,
            price="50.00",
            supplier=self.supplier,
        )

        sale = Order.objects.create(order_type="SALE", customer=self.customer, status="PENDING")
        OrderItem.objects.create(order=sale, item=self.item, quantity=2, price="50.00")
        sale.status = "COMPLETED"
        sale.save()

        purchase = Order.objects.create(order_type="PURCHASE", supplier=self.supplier, status="PENDING")
        OrderItem.objects.create(order=purchase, item=self.item, quantity=2, price="30.00")
        purchase.status = "COMPLETED"
        purchase.save()

    def test_statement_routes_require_login(self):
        for url in [
            reverse("accounting:customer_statement"),
            reverse("accounting:supplier_statement"),
            reverse("accounting:aging_report"),
            reverse("accounting:reports_center"),
        ]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)

    def test_aging_report_renders_for_authenticated_user(self):
        self.client.login(username=self.user.username, password=self.user_password)
        response = self.client.get(reverse("accounting:aging_report"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Client Aging")
        self.assertContains(response, "Supplier Aging")

    def test_reports_center_renders_for_authenticated_user(self):
        self.client.login(username=self.user.username, password=self.user_password)
        response = self.client.get(reverse("accounting:reports_center"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Reports Center")

    def test_customer_statement_advanced_mode_loads(self):
        self.client.login(username=self.user.username, password=self.user_password)
        response = self.client.get(
            reverse("accounting:customer_statement"),
            {"customer": self.customer.id, "mode": "advanced"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Opening Balance")

    def test_statement_and_aging_pdf_exports(self):
        self.client.login(username=self.user.username, password=self.user_password)

        customer_pdf = self.client.get(
            reverse("accounting:customer_statement"),
            {"customer": self.customer.id, "mode": "simple", "format": "pdf"},
        )
        supplier_pdf = self.client.get(
            reverse("accounting:supplier_statement"),
            {"supplier": self.supplier.id, "mode": "simple", "format": "pdf"},
        )
        aging_pdf = self.client.get(reverse("accounting:aging_report"), {"format": "pdf"})

        self.assertEqual(customer_pdf.status_code, 200)
        self.assertEqual(supplier_pdf.status_code, 200)
        self.assertEqual(aging_pdf.status_code, 200)
        self.assertEqual(customer_pdf["Content-Type"], "application/pdf")
