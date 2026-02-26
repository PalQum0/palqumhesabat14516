from django import forms
from django.core.exceptions import ValidationError
from .models import (
    Customer,
    CustomerCategory,
    CustomerLevel,
    CustomerCardType,
    CustomerBalanceEntry,
)


class CustomerForm(forms.ModelForm):
    """
    Form for adding and editing customers.
    """

    class Meta:
        model = Customer
        fields = [
            "name",
            "email",
            "phone",
            "address",
            "category",
            "level",
            "card_type",
            "segment",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Full Name"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "Email"}),
            "phone": forms.TextInput(attrs={"class": "form-control", "placeholder": "Phone Number"}),
            "address": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Address"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "level": forms.Select(attrs={"class": "form-select"}),
            "card_type": forms.Select(attrs={"class": "form-select"}),
            "segment": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_phone(self):
        phone = self.cleaned_data.get("phone")
        if phone:
            phone = phone.strip()
        return phone

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Hide is_active on create (only show on edit)
        if not self.instance or not self.instance.pk:
            self.fields.pop("is_active", None)


class CustomerCategoryForm(forms.ModelForm):
    class Meta:
        model = CustomerCategory
        fields = ["name", "description", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Category name"}),
            "description": forms.TextInput(attrs={"class": "form-control", "placeholder": "Description"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class CustomerLevelForm(forms.ModelForm):
    class Meta:
        model = CustomerLevel
        fields = ["name", "priority", "description", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Level name"}),
            "priority": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "description": forms.TextInput(attrs={"class": "form-control", "placeholder": "Description"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class CustomerCardTypeForm(forms.ModelForm):
    class Meta:
        model = CustomerCardType
        fields = ["name", "discount_percent", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Card type name"}),
            "discount_percent": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": 0}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class CustomerBalanceEntryForm(forms.ModelForm):
    class Meta:
        model = CustomerBalanceEntry
        fields = ["customer", "entry_type", "amount", "note"]
        widgets = {
            "customer": forms.Select(attrs={"class": "form-select"}),
            "entry_type": forms.Select(attrs={"class": "form-select"}),
            "amount": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "note": forms.TextInput(attrs={"class": "form-control", "placeholder": "Optional note"}),
        }
