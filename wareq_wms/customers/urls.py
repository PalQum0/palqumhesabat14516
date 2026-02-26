from django.urls import path
from . import views

app_name = "customers"

urlpatterns = [
    path("dashboard/", views.index, name="dashboard"),
    path("definitions/", views.customer_definitions, name="customer_definitions"),
    path("definitions/categories/", views.customer_categories, name="customer_categories"),
    path("definitions/levels/", views.customer_levels, name="customer_levels"),
    path("definitions/card-types/", views.customer_card_types, name="customer_card_types"),
    path("definitions/opening-balances/", views.customer_opening_balances, name="customer_opening_balances"),
    path("definitions/adjust-balances/", views.customer_balance_adjustments, name="customer_balance_adjustments"),
    path("definitions/balances-summary/", views.customer_balances_summary, name="customer_balances_summary"),
    path("", views.customer_list, name="customer_list"),
    path("create/", views.customer_create, name="customer_create"),
    path("<int:pk>/", views.customer_detail, name="customer_detail"),
    path("<int:pk>/edit/", views.customer_update, name="customer_update"),
    path("<int:pk>/delete/", views.customer_delete, name="customer_delete"),
    path("<int:pk>/reactivate/", views.customer_reactivate, name="customer_reactivate"),

    # JSON / AJAX
    path("api/list/", views.api_list, name="api_list"),
    path("api/search/", views.api_search, name="api_search"),
    path("api/stats/", views.api_stats, name="api_stats"),
    path("validate-email/", views.validate_email, name="validate_email"),
]
