from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from xhtml2pdf import pisa

from customers.models import Customer
from orders.models import Order
from suppliers.models import Supplier

from .forms import FinancialReceiptForm, PaymentVoucherForm
from .models import FinancialReceipt, PaymentVoucher
from .services import post_financial_receipt, post_payment_voucher


def _bucket_name(age_days):
    if age_days <= 30:
        return "0-30"
    if age_days <= 60:
        return "31-60"
    if age_days <= 90:
        return "61-90"
    return "90+"


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _render_pdf(template_name, context, filename):
    html = render_to_string(template_name, context)
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'filename="{filename}"'
    pdf_status = pisa.CreatePDF(html, dest=response)
    if pdf_status.err:
        return HttpResponse("Error generating PDF", status=500)
    return response


def _customer_opening_balance(customer, start_date):
    if not start_date:
        return Decimal("0.00")
    sales_total = sum(
        Decimal(o.total_amount or 0)
        for o in Order.objects.filter(
            customer=customer,
            order_type="SALE",
            status="COMPLETED",
            created_at__date__lt=start_date,
        )
    )
    receipts_total = sum(
        Decimal(r.amount)
        for r in FinancialReceipt.objects.filter(
            customer=customer,
            party_type="CUSTOMER",
            receipt_date__lt=start_date,
        )
    )
    return sales_total - receipts_total


def _supplier_opening_balance(supplier, start_date):
    if not start_date:
        return Decimal("0.00")
    purchases_total = sum(
        Decimal(o.total_amount or 0)
        for o in Order.objects.filter(
            supplier=supplier,
            order_type="PURCHASE",
            status="COMPLETED",
            created_at__date__lt=start_date,
        )
    )
    payments_total = sum(
        Decimal(v.amount)
        for v in PaymentVoucher.objects.filter(
            supplier=supplier,
            party_type="SUPPLIER",
            voucher_date__lt=start_date,
        )
    )
    return purchases_total - payments_total


def _apply_date_filters(orders_qs, events_qs, start_date, end_date, event_date_field):
    if start_date:
        orders_qs = orders_qs.filter(created_at__date__gte=start_date)
        events_qs = events_qs.filter(**{f"{event_date_field}__gte": start_date})
    if end_date:
        orders_qs = orders_qs.filter(created_at__date__lte=end_date)
        events_qs = events_qs.filter(**{f"{event_date_field}__lte": end_date})
    return orders_qs, events_qs


@login_required
def payment_voucher_list(request):
    vouchers = PaymentVoucher.objects.select_related("customer", "supplier").order_by("-created_at")
    return render(request, "accounting/payment_voucher_list.html", {"vouchers": vouchers})


@login_required
def payment_voucher_create(request):
    if request.method == "POST":
        form = PaymentVoucherForm(request.POST)
        if form.is_valid():
            voucher = form.save(commit=False)
            voucher.created_by = request.user
            voucher.save()
            post_payment_voucher(voucher)
            messages.success(request, f"Payment voucher {voucher.voucher_no} created.")
            return redirect("accounting:payment_voucher_list")
        messages.error(request, "Please fix the errors below.")
    else:
        form = PaymentVoucherForm()
    return render(request, "accounting/payment_voucher_form.html", {"form": form})


@login_required
def financial_receipt_list(request):
    receipts = FinancialReceipt.objects.select_related("customer", "supplier").order_by("-created_at")
    return render(request, "accounting/financial_receipt_list.html", {"receipts": receipts})


@login_required
def financial_receipt_create(request):
    if request.method == "POST":
        form = FinancialReceiptForm(request.POST)
        if form.is_valid():
            receipt = form.save(commit=False)
            receipt.created_by = request.user
            receipt.save()
            post_financial_receipt(receipt)
            messages.success(request, f"Financial receipt {receipt.receipt_no} created.")
            return redirect("accounting:financial_receipt_list")
        messages.error(request, "Please fix the errors below.")
    else:
        form = FinancialReceiptForm()
    return render(request, "accounting/financial_receipt_form.html", {"form": form})


@login_required
def reports_center(request):
    return render(request, "accounting/reports_center.html")


@login_required
def customer_statement(request):
    customers = Customer.objects.filter(is_active=True).order_by("name")
    customer_id = request.GET.get("customer")
    selected_customer = customers.filter(pk=customer_id).first() if customer_id else None

    mode = request.GET.get("mode", "simple")
    if mode not in ["simple", "advanced"]:
        mode = "simple"

    start_date = _parse_date(request.GET.get("start_date")) if mode == "advanced" else None
    end_date = _parse_date(request.GET.get("end_date")) if mode == "advanced" else None

    transactions = []
    opening_balance = Decimal("0.00")
    running_balance = Decimal("0.00")
    total_debits = Decimal("0.00")
    total_credits = Decimal("0.00")

    if selected_customer:
        if mode == "advanced" and start_date:
            opening_balance = _customer_opening_balance(selected_customer, start_date)

        sales_orders = Order.objects.filter(
            customer=selected_customer, order_type="SALE", status="COMPLETED"
        ).order_by("created_at")
        receipts = FinancialReceipt.objects.filter(
            customer=selected_customer, party_type="CUSTOMER"
        ).order_by("receipt_date", "id")

        sales_orders, receipts = _apply_date_filters(sales_orders, receipts, start_date, end_date, "receipt_date")

        for order in sales_orders:
            amount = Decimal(order.total_amount or 0)
            total_debits += amount
            transactions.append(
                {
                    "date": order.created_at.date(),
                    "reference": f"ORD-{order.id}",
                    "description": "Sales Invoice",
                    "debit": amount,
                    "credit": Decimal("0.00"),
                }
            )

        for receipt in receipts:
            amount = Decimal(receipt.amount)
            total_credits += amount
            transactions.append(
                {
                    "date": receipt.receipt_date,
                    "reference": receipt.receipt_no,
                    "description": "Customer Receipt",
                    "debit": Decimal("0.00"),
                    "credit": amount,
                }
            )

        transactions.sort(key=lambda x: (x["date"], x["reference"]))
        running_balance = opening_balance
        for row in transactions:
            running_balance += row["debit"] - row["credit"]
            row["balance"] = running_balance

    context = {
        "customers": customers,
        "selected_customer": selected_customer,
        "transactions": transactions,
        "mode": mode,
        "start_date": start_date,
        "end_date": end_date,
        "opening_balance": opening_balance,
        "total_debits": total_debits,
        "total_credits": total_credits,
        "closing_balance": running_balance,
    }

    if request.GET.get("format") == "pdf" and selected_customer:
        return _render_pdf("accounting/pdf/customer_statement_pdf.html", context, f"customer_statement_{selected_customer.id}.pdf")

    return render(request, "accounting/customer_statement.html", context)


@login_required
def supplier_statement(request):
    suppliers = Supplier.objects.filter(is_active=True).order_by("name")
    supplier_id = request.GET.get("supplier")
    selected_supplier = suppliers.filter(pk=supplier_id).first() if supplier_id else None

    mode = request.GET.get("mode", "simple")
    if mode not in ["simple", "advanced"]:
        mode = "simple"

    start_date = _parse_date(request.GET.get("start_date")) if mode == "advanced" else None
    end_date = _parse_date(request.GET.get("end_date")) if mode == "advanced" else None

    transactions = []
    opening_balance = Decimal("0.00")
    running_balance = Decimal("0.00")
    total_debits = Decimal("0.00")
    total_credits = Decimal("0.00")

    if selected_supplier:
        if mode == "advanced" and start_date:
            opening_balance = _supplier_opening_balance(selected_supplier, start_date)

        purchase_orders = Order.objects.filter(
            supplier=selected_supplier, order_type="PURCHASE", status="COMPLETED"
        ).order_by("created_at")
        payments = PaymentVoucher.objects.filter(
            supplier=selected_supplier, party_type="SUPPLIER"
        ).order_by("voucher_date", "id")

        purchase_orders, payments = _apply_date_filters(purchase_orders, payments, start_date, end_date, "voucher_date")

        for order in purchase_orders:
            amount = Decimal(order.total_amount or 0)
            total_credits += amount
            transactions.append(
                {
                    "date": order.created_at.date(),
                    "reference": f"ORD-{order.id}",
                    "description": "Purchase Invoice",
                    "debit": Decimal("0.00"),
                    "credit": amount,
                }
            )

        for payment in payments:
            amount = Decimal(payment.amount)
            total_debits += amount
            transactions.append(
                {
                    "date": payment.voucher_date,
                    "reference": payment.voucher_no,
                    "description": "Supplier Payment",
                    "debit": amount,
                    "credit": Decimal("0.00"),
                }
            )

        transactions.sort(key=lambda x: (x["date"], x["reference"]))
        running_balance = opening_balance
        for row in transactions:
            running_balance += row["credit"] - row["debit"]
            row["balance"] = running_balance

    context = {
        "suppliers": suppliers,
        "selected_supplier": selected_supplier,
        "transactions": transactions,
        "mode": mode,
        "start_date": start_date,
        "end_date": end_date,
        "opening_balance": opening_balance,
        "total_debits": total_debits,
        "total_credits": total_credits,
        "closing_balance": running_balance,
    }

    if request.GET.get("format") == "pdf" and selected_supplier:
        return _render_pdf("accounting/pdf/supplier_statement_pdf.html", context, f"supplier_statement_{selected_supplier.id}.pdf")

    return render(request, "accounting/supplier_statement.html", context)


def _customer_invoice_aging_rows():
    rows = []
    bucket_totals = {"b0_30": Decimal("0.00"), "b31_60": Decimal("0.00"), "b61_90": Decimal("0.00"), "b90_plus": Decimal("0.00")}

    for customer in Customer.objects.filter(is_active=True).order_by("name"):
        invoices = list(
            Order.objects.filter(customer=customer, order_type="SALE", status="COMPLETED").order_by("created_at")
        )
        receipts_total = sum(
            Decimal(r.amount) for r in FinancialReceipt.objects.filter(customer=customer, party_type="CUSTOMER")
        )

        remaining_receipts = receipts_total
        for invoice in invoices:
            invoice_total = Decimal(invoice.total_amount or 0)
            applied = min(invoice_total, max(Decimal("0.00"), remaining_receipts))
            outstanding = invoice_total - applied
            remaining_receipts -= applied

            if outstanding > 0:
                age_days = (date.today() - invoice.created_at.date()).days
                bucket = _bucket_name(age_days)
                if bucket == "0-30":
                    bucket_totals["b0_30"] += outstanding
                elif bucket == "31-60":
                    bucket_totals["b31_60"] += outstanding
                elif bucket == "61-90":
                    bucket_totals["b61_90"] += outstanding
                else:
                    bucket_totals["b90_plus"] += outstanding
                rows.append(
                    {
                        "party": customer.name,
                        "invoice_ref": f"ORD-{invoice.id}",
                        "invoice_date": invoice.created_at.date(),
                        "outstanding": outstanding,
                        "age_days": age_days,
                        "bucket": bucket,
                    }
                )

    return rows, bucket_totals


def _supplier_invoice_aging_rows():
    rows = []
    bucket_totals = {"b0_30": Decimal("0.00"), "b31_60": Decimal("0.00"), "b61_90": Decimal("0.00"), "b90_plus": Decimal("0.00")}

    for supplier in Supplier.objects.filter(is_active=True).order_by("name"):
        bills = list(
            Order.objects.filter(supplier=supplier, order_type="PURCHASE", status="COMPLETED").order_by("created_at")
        )
        payments_total = sum(
            Decimal(v.amount) for v in PaymentVoucher.objects.filter(supplier=supplier, party_type="SUPPLIER")
        )

        remaining_payments = payments_total
        for bill in bills:
            bill_total = Decimal(bill.total_amount or 0)
            applied = min(bill_total, max(Decimal("0.00"), remaining_payments))
            outstanding = bill_total - applied
            remaining_payments -= applied

            if outstanding > 0:
                age_days = (date.today() - bill.created_at.date()).days
                bucket = _bucket_name(age_days)
                if bucket == "0-30":
                    bucket_totals["b0_30"] += outstanding
                elif bucket == "31-60":
                    bucket_totals["b31_60"] += outstanding
                elif bucket == "61-90":
                    bucket_totals["b61_90"] += outstanding
                else:
                    bucket_totals["b90_plus"] += outstanding
                rows.append(
                    {
                        "party": supplier.name,
                        "invoice_ref": f"ORD-{bill.id}",
                        "invoice_date": bill.created_at.date(),
                        "outstanding": outstanding,
                        "age_days": age_days,
                        "bucket": bucket,
                    }
                )

    return rows, bucket_totals


@login_required
def aging_report(request):
    customer_rows, customer_bucket_totals = _customer_invoice_aging_rows()
    supplier_rows, supplier_bucket_totals = _supplier_invoice_aging_rows()

    context = {
        "customer_rows": customer_rows,
        "supplier_rows": supplier_rows,
        "customer_bucket_totals": customer_bucket_totals,
        "supplier_bucket_totals": supplier_bucket_totals,
    }

    if request.GET.get("format") == "pdf":
        return _render_pdf("accounting/pdf/aging_report_pdf.html", context, "aging_report.pdf")

    return render(request, "accounting/aging_report.html", context)
