from django import forms

from .models import FinancialReceipt, PaymentVoucher


class PaymentVoucherForm(forms.ModelForm):
    class Meta:
        model = PaymentVoucher
        fields = [
            "voucher_date",
            "party_type",
            "customer",
            "supplier",
            "amount",
            "payment_method",
            "reference",
            "notes",
        ]
        widgets = {
            "voucher_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "party_type": forms.Select(attrs={"class": "form-select"}),
            "customer": forms.Select(attrs={"class": "form-select"}),
            "supplier": forms.Select(attrs={"class": "form-select"}),
            "amount": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
            "payment_method": forms.Select(attrs={"class": "form-select"}),
            "reference": forms.TextInput(attrs={"class": "form-control"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }


class FinancialReceiptForm(forms.ModelForm):
    class Meta:
        model = FinancialReceipt
        fields = [
            "receipt_date",
            "party_type",
            "customer",
            "supplier",
            "amount",
            "receipt_method",
            "reference",
            "notes",
        ]
        widgets = {
            "receipt_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "party_type": forms.Select(attrs={"class": "form-select"}),
            "customer": forms.Select(attrs={"class": "form-select"}),
            "supplier": forms.Select(attrs={"class": "form-select"}),
            "amount": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
            "receipt_method": forms.Select(attrs={"class": "form-select"}),
            "reference": forms.TextInput(attrs={"class": "form-control"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

