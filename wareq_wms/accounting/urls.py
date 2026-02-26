from django.urls import path

from . import views

app_name = "accounting"

urlpatterns = [
    path("reports/center/", views.reports_center, name="reports_center"),
    path("payment-vouchers/", views.payment_voucher_list, name="payment_voucher_list"),
    path("payment-vouchers/create/", views.payment_voucher_create, name="payment_voucher_create"),
    path("financial-receipts/", views.financial_receipt_list, name="financial_receipt_list"),
    path("financial-receipts/create/", views.financial_receipt_create, name="financial_receipt_create"),
    path("statements/customers/", views.customer_statement, name="customer_statement"),
    path("statements/suppliers/", views.supplier_statement, name="supplier_statement"),
    path("reports/aging/", views.aging_report, name="aging_report"),
]
