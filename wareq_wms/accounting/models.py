from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from customers.models import Customer
from suppliers.models import Supplier


class ChartOfAccount(models.Model):
    ACCOUNT_TYPES = (
        ("ASSET", "Asset"),
        ("LIABILITY", "Liability"),
        ("EQUITY", "Equity"),
        ("REVENUE", "Revenue"),
        ("EXPENSE", "Expense"),
    )
    BALANCE_TYPES = (
        ("DEBIT", "Debit"),
        ("CREDIT", "Credit"),
    )

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    account_type = models.CharField(max_length=20, choices=ACCOUNT_TYPES)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
    )
    opening_balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    opening_balance_type = models.CharField(max_length=10, choices=BALANCE_TYPES, default="DEBIT")
    is_group = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]

    def clean(self):
        if self.parent_id and self.parent_id == self.id:
            raise ValidationError("Account cannot be its own parent.")

    @property
    def opening_signed_balance(self):
        sign = Decimal("1.00") if self.opening_balance_type == "DEBIT" else Decimal("-1.00")
        return sign * Decimal(self.opening_balance or 0)

    @property
    def movement_balance(self):
        agg = self.journal_lines.aggregate(
            total_debit=models.Sum("debit"),
            total_credit=models.Sum("credit"),
        )
        total_debit = Decimal(agg["total_debit"] or 0)
        total_credit = Decimal(agg["total_credit"] or 0)
        return total_debit - total_credit

    @property
    def current_balance(self):
        return self.opening_signed_balance + self.movement_balance

    def __str__(self):
        return f"{self.code} - {self.name}"


class JournalEntry(models.Model):
    entry_date = models.DateField(auto_now_add=True)
    reference = models.CharField(max_length=60, unique=True)
    description = models.CharField(max_length=255, blank=True)
    source_order = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="journal_entry",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="journal_entries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def total_debits(self):
        total = self.lines.aggregate(total=models.Sum("debit"))["total"]
        return total or Decimal("0.00")

    @property
    def total_credits(self):
        total = self.lines.aggregate(total=models.Sum("credit"))["total"]
        return total or Decimal("0.00")

    def is_balanced(self):
        return self.total_debits == self.total_credits

    def assert_balanced(self):
        if not self.is_balanced():
            raise ValidationError("Journal entry is not balanced.")

    def __str__(self):
        return self.reference


class JournalLine(models.Model):
    entry = models.ForeignKey(
        JournalEntry,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    account = models.ForeignKey(
        ChartOfAccount,
        on_delete=models.PROTECT,
        related_name="journal_lines",
    )
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    memo = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]

    def clean(self):
        debit = Decimal(self.debit or 0)
        credit = Decimal(self.credit or 0)
        has_debit = debit > Decimal("0")
        has_credit = credit > Decimal("0")
        if has_debit == has_credit:
            raise ValidationError("Journal line must have either debit or credit (not both).")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.account.code} (D:{self.debit} C:{self.credit})"


class PaymentVoucher(models.Model):
    PARTY_TYPES = (
        ("SUPPLIER", "Supplier"),
        ("CUSTOMER", "Customer"),
    )
    PAYMENT_METHODS = (
        ("CASH", "Cash"),
        ("BANK_TRANSFER", "Bank Transfer"),
        ("CHEQUE", "Cheque"),
        ("CARD", "Card"),
    )

    voucher_no = models.CharField(max_length=30, unique=True, blank=True)
    voucher_date = models.DateField(default=timezone.now)
    party_type = models.CharField(max_length=10, choices=PARTY_TYPES)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payment_vouchers",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payment_vouchers",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default="CASH")
    reference = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    journal_entry = models.OneToOneField(
        JournalEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_voucher",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_payment_vouchers",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        amount = Decimal(self.amount or 0)
        if amount <= Decimal("0"):
            raise ValidationError("Amount must be greater than zero.")
        if self.party_type == "SUPPLIER":
            if not self.supplier or self.customer:
                raise ValidationError("Supplier payment must have supplier only.")
        if self.party_type == "CUSTOMER":
            if not self.customer or self.supplier:
                raise ValidationError("Customer payment must have customer only.")

    def save(self, *args, **kwargs):
        self.clean()
        if not self.voucher_no:
            next_id = (PaymentVoucher.objects.order_by("-id").values_list("id", flat=True).first() or 0) + 1
            self.voucher_no = f"PV-{next_id:06d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.voucher_no


class FinancialReceipt(models.Model):
    PARTY_TYPES = (
        ("CUSTOMER", "Customer"),
        ("SUPPLIER", "Supplier"),
    )
    RECEIPT_METHODS = PaymentVoucher.PAYMENT_METHODS

    receipt_no = models.CharField(max_length=30, unique=True, blank=True)
    receipt_date = models.DateField(default=timezone.now)
    party_type = models.CharField(max_length=10, choices=PARTY_TYPES)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_receipts",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_receipts",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    receipt_method = models.CharField(max_length=20, choices=RECEIPT_METHODS, default="CASH")
    reference = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    journal_entry = models.OneToOneField(
        JournalEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="financial_receipt",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_financial_receipts",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        amount = Decimal(self.amount or 0)
        if amount <= Decimal("0"):
            raise ValidationError("Amount must be greater than zero.")
        if self.party_type == "CUSTOMER":
            if not self.customer or self.supplier:
                raise ValidationError("Customer receipt must have customer only.")
        if self.party_type == "SUPPLIER":
            if not self.supplier or self.customer:
                raise ValidationError("Supplier receipt must have supplier only.")

    def save(self, *args, **kwargs):
        self.clean()
        if not self.receipt_no:
            next_id = (FinancialReceipt.objects.order_by("-id").values_list("id", flat=True).first() or 0) + 1
            self.receipt_no = f"FR-{next_id:06d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.receipt_no
