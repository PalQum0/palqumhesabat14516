from django.contrib import admin
from .models import (
    Customer,
    CustomerCategory,
    CustomerLevel,
    CustomerCardType,
    CustomerBalanceEntry,
)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    """
    Custom admin interface for managing customers.
    """
    list_display = ("id", "name", "email", "phone", "segment", "is_active", "created_at")
    search_fields = ("name", "email", "phone")
    list_filter = ("segment", "is_active", "created_at")
    readonly_fields = ("created_at", "updated_at")
    actions = ["make_inactive", "make_active"]

    @admin.action(description="Deactivate selected customers")
    def make_inactive(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description="Reactivate selected customers")
    def make_active(self, request, queryset):
        queryset.update(is_active=True)


@admin.register(CustomerCategory)
class CustomerCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    search_fields = ("name",)
    list_filter = ("is_active",)


@admin.register(CustomerLevel)
class CustomerLevelAdmin(admin.ModelAdmin):
    list_display = ("name", "priority", "is_active", "created_at")
    search_fields = ("name",)
    list_filter = ("is_active",)


@admin.register(CustomerCardType)
class CustomerCardTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "discount_percent", "is_active", "created_at")
    search_fields = ("name",)
    list_filter = ("is_active",)


@admin.register(CustomerBalanceEntry)
class CustomerBalanceEntryAdmin(admin.ModelAdmin):
    list_display = ("customer", "entry_type", "amount", "created_by", "created_at")
    search_fields = ("customer__name", "note")
    list_filter = ("entry_type", "created_at")
