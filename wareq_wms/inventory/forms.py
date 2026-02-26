from django import forms
from django.core.exceptions import ValidationError
from .models import (
    Item,
    SalePriceCategory,
    InventorySetting,
    OpeningStockEntry,
    ItemCategory,
    Unit,
    ItemUnitConversion,
)


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = [
            "sku",
            "barcode",
            "name",
            "category_ref",
            "description",
            "quantity",
            "min_stock",
            "base_unit",
            "cost_price",
            "price",
            "supplier",
            "is_active",
        ]
        widgets = {
            "sku": forms.TextInput(attrs={"class": "form-control", "placeholder": "Enter SKU"}),
            "barcode": forms.TextInput(attrs={"class": "form-control", "placeholder": "Optional barcode"}),
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Enter item name"}),
            "category_ref": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={
                "class": "form-control", "rows": 3, "placeholder": "Optional description"
            }),
            "quantity": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "min_stock": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "base_unit": forms.Select(attrs={"class": "form-select"}),
            "cost_price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "supplier": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category_ref"].queryset = ItemCategory.objects.filter(is_active=True).order_by("name")
        self.fields["base_unit"].queryset = Unit.objects.filter(is_active=True).order_by("name")

    def clean_sku(self):
        """Ensure SKU is unique."""
        sku = self.cleaned_data["sku"]
        if Item.objects.exclude(pk=self.instance.pk).filter(sku=sku).exists():
            raise ValidationError("This SKU already exists. Please choose another.")
        return sku

    def clean_quantity(self):
        """Prevent negative stock."""
        qty = self.cleaned_data["quantity"]
        if qty < 0:
            raise ValidationError("Quantity cannot be negative.")
        return qty

    def clean_barcode(self):
        barcode = self.cleaned_data.get("barcode")
        if not barcode:
            return barcode
        if Item.objects.exclude(pk=self.instance.pk).filter(barcode=barcode).exists():
            raise ValidationError("This barcode already exists. Please choose another.")
        return barcode

    def clean(self):
        cleaned_data = super().clean()
        cost = cleaned_data.get("cost_price")
        price = cleaned_data.get("price")
        if cost is not None and cost < 0:
            self.add_error("cost_price", "Cost price cannot be negative.")
        if price is not None and price < 0:
            self.add_error("price", "Price cannot be negative.")
        return cleaned_data


class StockAdjustmentForm(forms.Form):
    """Form to adjust stock for managers."""
    amount = forms.IntegerField(
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Enter adjustment (e.g., +10 or -5)"})
    )
    reason = forms.CharField(
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Reason for stock adjustment"}),
        max_length=255
    )

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount == 0:
            raise ValidationError("Adjustment amount cannot be zero.")
        return amount


class SalePriceCategoryForm(forms.ModelForm):
    class Meta:
        model = SalePriceCategory
        fields = ["name", "markup_percent", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Category name"}),
            "markup_percent": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class InventorySettingForm(forms.ModelForm):
    class Meta:
        model = InventorySetting
        fields = ["default_min_stock", "allow_negative_stock", "auto_generate_barcode"]
        widgets = {
            "default_min_stock": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "allow_negative_stock": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "auto_generate_barcode": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class OpeningStockEntryForm(forms.ModelForm):
    class Meta:
        model = OpeningStockEntry
        fields = ["item", "quantity", "cost_price", "note"]
        widgets = {
            "item": forms.Select(attrs={"class": "form-select"}),
            "quantity": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "cost_price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": 0}),
            "note": forms.TextInput(attrs={"class": "form-control", "placeholder": "Optional note"}),
        }


class PriceAdjustForm(forms.Form):
    item = forms.ModelChoiceField(queryset=Item.objects.all(), widget=forms.Select(attrs={"class": "form-select"}))
    new_price = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": 0}),
    )
    reason = forms.CharField(
        max_length=255, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Reason"})
    )


class ItemCategoryForm(forms.ModelForm):
    class Meta:
        model = ItemCategory
        fields = ["name", "description", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Category name"}),
            "description": forms.TextInput(attrs={"class": "form-control", "placeholder": "Description"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class UnitForm(forms.ModelForm):
    class Meta:
        model = Unit
        fields = ["name", "symbol", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Unit name (Piece, Carton, Box)"}),
            "symbol": forms.TextInput(attrs={"class": "form-control", "placeholder": "Optional short symbol"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class ItemUnitConversionForm(forms.ModelForm):
    class Meta:
        model = ItemUnitConversion
        fields = ["unit", "factor"]
        widgets = {
            "unit": forms.Select(attrs={"class": "form-select"}),
            "factor": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
        }
