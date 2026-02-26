from django.contrib import admin
from .models import (
    Item,
    StockMovement,
    SalePriceCategory,
    InventorySetting,
    OpeningStockEntry,
    SalePriceAdjustmentVoucher,
    SalePriceAdjustmentLine,
    ItemCategory,
    Unit,
    ItemUnitConversion,
)


class StockMovementInline(admin.TabularInline):
    model = StockMovement
    extra = 0
    readonly_fields = ("change", "old_quantity", "new_quantity", "reason", "updated_by", "created_at")
    can_delete = False
    ordering = ("-created_at",)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = (
        "id", "sku", "barcode", "name", "category_ref", "base_unit", "quantity", "min_stock",
        "cost_price", "price", "is_active", "supplier", "created_at", "updated_at"
    )
    list_editable = ("quantity", "price")  # quick inline editing
    search_fields = ("name", "sku", "barcode", "category_ref__name", "description", "supplier__name")
    list_filter = ("is_active", "category_ref", "base_unit", "supplier", "created_at")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "updated_at")

    inlines = [StockMovementInline]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("item", "change", "old_quantity", "new_quantity", "reason", "updated_by", "created_at")
    list_filter = ("created_at", "updated_by")
    search_fields = ("item__sku", "item__name", "reason")
    readonly_fields = ("item", "change", "old_quantity", "new_quantity", "reason", "updated_by", "created_at")
    ordering = ("-created_at",)


@admin.register(SalePriceCategory)
class SalePriceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "markup_percent", "is_active", "created_at")
    search_fields = ("name",)
    list_filter = ("is_active",)


@admin.register(InventorySetting)
class InventorySettingAdmin(admin.ModelAdmin):
    list_display = ("default_min_stock", "allow_negative_stock", "auto_generate_barcode", "updated_by", "updated_at")


@admin.register(OpeningStockEntry)
class OpeningStockEntryAdmin(admin.ModelAdmin):
    list_display = ("item", "quantity", "cost_price", "created_by", "created_at")
    search_fields = ("item__name", "item__sku")


class SalePriceAdjustmentLineInline(admin.TabularInline):
    model = SalePriceAdjustmentLine
    extra = 0


@admin.register(SalePriceAdjustmentVoucher)
class SalePriceAdjustmentVoucherAdmin(admin.ModelAdmin):
    list_display = ("voucher_no", "reason", "created_by", "created_at")
    inlines = [SalePriceAdjustmentLineInline]


@admin.register(ItemCategory)
class ItemCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    search_fields = ("name",)
    list_filter = ("is_active",)


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("name", "symbol", "is_active", "created_at")
    search_fields = ("name", "symbol")
    list_filter = ("is_active",)


@admin.register(ItemUnitConversion)
class ItemUnitConversionAdmin(admin.ModelAdmin):
    list_display = ("item", "unit", "factor")
    search_fields = ("item__name", "item__sku", "unit__name")
