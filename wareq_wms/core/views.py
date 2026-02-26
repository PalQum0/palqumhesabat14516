from django.shortcuts import render, redirect
from django.contrib import messages
from django.db.models import Count
from django.contrib.auth.decorators import login_required
from .form import ContactForm
from orders.models import Order
from customers.models import Customer
from suppliers.models import Supplier
from inventory.models import Item
from accounting.models import PaymentVoucher, FinancialReceipt
from datetime import date

def index(request):
    stats = {
        "items_count": Item.objects.count(),
        "orders_count": Order.objects.count(),
        "customers_count": Customer.objects.count(),
        "suppliers_count": Supplier.objects.count(),
    }
    return render(request, "core/index.html", {"stats": stats})

def about(request):
    return render(request, "core/about.html")

@login_required
def dashboard(request):
    month_labels = []
    sales_series = []
    purchase_series = []
    expense_series = []
    profit_series = []

    today = date.today()
    for i in range(11, -1, -1):
        y = today.year
        m = today.month - i
        while m <= 0:
            y -= 1
            m += 12
        month_start = date(y, m, 1)
        if m == 12:
            month_end = date(y + 1, 1, 1)
        else:
            month_end = date(y, m + 1, 1)

        month_sales = sum(
            float(o.total_amount or 0)
            for o in Order.objects.filter(
                order_type="SALE",
                status="COMPLETED",
                created_at__date__gte=month_start,
                created_at__date__lt=month_end,
            )
        )
        month_purchases = sum(
            float(o.total_amount or 0)
            for o in Order.objects.filter(
                order_type="PURCHASE",
                status="COMPLETED",
                created_at__date__gte=month_start,
                created_at__date__lt=month_end,
            )
        )
        month_supplier_payments = sum(
            float(v.amount)
            for v in PaymentVoucher.objects.filter(
                party_type="SUPPLIER",
                voucher_date__gte=month_start,
                voucher_date__lt=month_end,
            )
        )
        month_customer_refunds = sum(
            float(v.amount)
            for v in PaymentVoucher.objects.filter(
                party_type="CUSTOMER",
                voucher_date__gte=month_start,
                voucher_date__lt=month_end,
            )
        )

        month_expense = month_purchases + month_customer_refunds + month_supplier_payments
        month_profit = month_sales - month_expense

        month_labels.append(month_start.strftime("%b %Y"))
        sales_series.append(round(month_sales, 2))
        purchase_series.append(round(month_purchases, 2))
        expense_series.append(round(month_expense, 2))
        profit_series.append(round(month_profit, 2))

    context = {
        "orders_count": Order.objects.count(),
        "customers_count": Customer.objects.count(),
        "suppliers_count": Supplier.objects.count(),
        "items_count": Item.objects.count(),
        "recent_orders": Order.objects.order_by("-id")[:5],
        "recent_customers": Customer.objects.order_by("-id")[:5],
        "month_labels": month_labels,
        "sales_series": sales_series,
        "purchase_series": purchase_series,
        "expense_series": expense_series,
        "profit_series": profit_series,
    }
    return render(request, "core/dashboard.html", context)

def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            # Here you can send email or save to DB
            messages.success(request, "Your message has been sent! We'll get back to you soon.")
            return redirect("core:contact")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = ContactForm()
    return render(request, "core/contact.html", {"form": form})
