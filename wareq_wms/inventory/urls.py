from django.urls import path
from . import views

app_name = "inventory"

urlpatterns = [
    # Dashboard
    path("dashboard/", views.index, name="index"),
    path("definitions/", views.inventory_definitions, name="inventory_definitions"),
    path("definitions/categories/", views.inventory_categories, name="inventory_categories"),
    path("definitions/units/", views.inventory_units, name="inventory_units"),
    path("definitions/sale-price-categories/", views.sale_price_categories, name="sale_price_categories"),
    path("definitions/settings/", views.inventory_settings, name="inventory_settings"),
    path("definitions/stock-count-match/", views.stock_count_match, name="stock_count_match"),
    path("definitions/opening-stock-balances/", views.opening_stock_balances, name="opening_stock_balances"),
    path("definitions/adjust-zero-cost-prices/", views.adjust_zero_cost_prices, name="adjust_zero_cost_prices"),
    path("definitions/adjust-sale-prices/", views.adjust_sale_prices, name="adjust_sale_prices"),
    path("definitions/sale-price-adjustment-voucher/", views.sale_price_adjustment_voucher, name="sale_price_adjustment_voucher"),

    # CRUD
    path("", views.item_list, name="item_list"),
    path("create/", views.item_create, name="item_create"),
    path("<int:pk>/", views.item_detail, name="item_detail"),
    path("<int:pk>/edit/", views.item_update, name="item_update"),
    path("<int:pk>/delete/", views.item_delete, name="item_delete"),
    path("report/", views.stock_report, name="stock_report"),

    # AJAX / JSON endpoints
    path("search-items/", views.search_items, name="search_items"),
    path("validate-sku/", views.validate_sku, name="validate_sku"),
    path("validate-barcode/", views.validate_barcode, name="validate_barcode"),
    path("<int:pk>/update-stock/", views.update_stock, name="update_stock"),
]
