from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    ChartOfAccount,
    FinancialReceipt,
    JournalEntry,
    JournalLine,
    PaymentVoucher,
)


DEFAULT_ACCOUNTS = [
    {"code": "1000", "name": "Cash on Hand", "account_type": "ASSET"},
    {"code": "1100", "name": "Accounts Receivable", "account_type": "ASSET"},
    {"code": "1200", "name": "Inventory", "account_type": "ASSET"},
    {"code": "2000", "name": "Accounts Payable", "account_type": "LIABILITY"},
    {"code": "4000", "name": "Sales Revenue", "account_type": "REVENUE"},
    {"code": "4100", "name": "Supplier Rebate Income", "account_type": "REVENUE"},
    {"code": "5000", "name": "Customer Refund Expense", "account_type": "EXPENSE"},
]


def ensure_default_accounts():
    accounts = {}
    for definition in DEFAULT_ACCOUNTS:
        account, _ = ChartOfAccount.objects.get_or_create(
            code=definition["code"],
            defaults={
                "name": definition["name"],
                "account_type": definition["account_type"],
                "is_active": True,
            },
        )
        accounts[definition["code"]] = account
    return accounts


@transaction.atomic
def post_order_completion(order, user=None):
    if order.status != "COMPLETED":
        raise ValidationError("Only completed orders can be posted to accounting.")

    if hasattr(order, "journal_entry"):
        return order.journal_entry

    amount = Decimal(order.total_amount or 0).quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValidationError("Order total must be positive to create journal entry.")

    accounts = ensure_default_accounts()
    reference = f"ORD-{order.id}"
    description = f"{order.order_type} order posting for order #{order.id}"

    entry = JournalEntry.objects.create(
        reference=reference,
        description=description,
        source_order=order,
        created_by=user if user and user.is_authenticated else None,
    )

    if order.order_type == "SALE":
        JournalLine.objects.create(
            entry=entry,
            account=accounts["1100"],
            debit=amount,
            memo="Recognize receivable from sale",
        )
        JournalLine.objects.create(
            entry=entry,
            account=accounts["4000"],
            credit=amount,
            memo="Recognize sales revenue",
        )
    elif order.order_type == "PURCHASE":
        JournalLine.objects.create(
            entry=entry,
            account=accounts["1200"],
            debit=amount,
            memo="Recognize inventory received",
        )
        JournalLine.objects.create(
            entry=entry,
            account=accounts["2000"],
            credit=amount,
            memo="Recognize payable to supplier",
        )
    else:
        raise ValidationError(f"Unsupported order type: {order.order_type}")

    entry.assert_balanced()
    return entry


@transaction.atomic
def post_payment_voucher(voucher: PaymentVoucher):
    if voucher.journal_entry_id:
        return voucher.journal_entry

    amount = Decimal(voucher.amount or 0).quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValidationError("Voucher amount must be positive.")

    accounts = ensure_default_accounts()
    entry = JournalEntry.objects.create(
        reference=voucher.voucher_no,
        description=f"Payment voucher {voucher.voucher_no}",
        created_by=voucher.created_by,
    )

    if voucher.party_type == "SUPPLIER":
        JournalLine.objects.create(
            entry=entry,
            account=accounts["2000"],
            debit=amount,
            memo="Supplier payment reduces payable",
        )
        JournalLine.objects.create(
            entry=entry,
            account=accounts["1000"],
            credit=amount,
            memo="Cash paid",
        )
    else:
        JournalLine.objects.create(
            entry=entry,
            account=accounts["5000"],
            debit=amount,
            memo="Customer refund expense",
        )
        JournalLine.objects.create(
            entry=entry,
            account=accounts["1000"],
            credit=amount,
            memo="Cash paid",
        )

    entry.assert_balanced()
    voucher.journal_entry = entry
    voucher.save(update_fields=["journal_entry"])
    return entry


@transaction.atomic
def post_financial_receipt(receipt: FinancialReceipt):
    if receipt.journal_entry_id:
        return receipt.journal_entry

    amount = Decimal(receipt.amount or 0).quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValidationError("Receipt amount must be positive.")

    accounts = ensure_default_accounts()
    entry = JournalEntry.objects.create(
        reference=receipt.receipt_no,
        description=f"Financial receipt {receipt.receipt_no}",
        created_by=receipt.created_by,
    )

    JournalLine.objects.create(
        entry=entry,
        account=accounts["1000"],
        debit=amount,
        memo="Cash received",
    )

    if receipt.party_type == "CUSTOMER":
        JournalLine.objects.create(
            entry=entry,
            account=accounts["1100"],
            credit=amount,
            memo="Customer receipt reduces receivable",
        )
    else:
        JournalLine.objects.create(
            entry=entry,
            account=accounts["4100"],
            credit=amount,
            memo="Supplier rebate / adjustment income",
        )

    entry.assert_balanced()
    receipt.journal_entry = entry
    receipt.save(update_fields=["journal_entry"])
    return entry
