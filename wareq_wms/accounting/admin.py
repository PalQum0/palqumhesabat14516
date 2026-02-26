from django.contrib import admin

from .models import ChartOfAccount, FinancialReceipt, JournalEntry, JournalLine, PaymentVoucher


@admin.register(ChartOfAccount)
class ChartOfAccountAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "account_type", "parent", "opening_balance", "opening_balance_type", "is_active")
    list_filter = ("account_type", "opening_balance_type", "is_active")
    search_fields = ("code", "name")
    ordering = ("code",)


class JournalLineInline(admin.TabularInline):
    model = JournalLine
    extra = 0


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ("reference", "entry_date", "source_order", "total_debits", "total_credits")
    search_fields = ("reference", "description")
    list_filter = ("entry_date",)
    inlines = [JournalLineInline]
    readonly_fields = ("created_at",)


@admin.register(JournalLine)
class JournalLineAdmin(admin.ModelAdmin):
    list_display = ("entry", "account", "debit", "credit")
    list_filter = ("account__account_type",)
    search_fields = ("entry__reference", "account__code", "account__name", "memo")


@admin.register(PaymentVoucher)
class PaymentVoucherAdmin(admin.ModelAdmin):
    list_display = ("voucher_no", "voucher_date", "party_type", "customer", "supplier", "amount", "payment_method")
    list_filter = ("party_type", "payment_method", "voucher_date")
    search_fields = ("voucher_no", "reference", "customer__name", "supplier__name")
    readonly_fields = ("created_at",)


@admin.register(FinancialReceipt)
class FinancialReceiptAdmin(admin.ModelAdmin):
    list_display = ("receipt_no", "receipt_date", "party_type", "customer", "supplier", "amount", "receipt_method")
    list_filter = ("party_type", "receipt_method", "receipt_date")
    search_fields = ("receipt_no", "reference", "customer__name", "supplier__name")
    readonly_fields = ("created_at",)
