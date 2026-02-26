from django.db import models, transaction
from django.core.exceptions import ValidationError
from django.conf import settings
from suppliers.models import Supplier


class ItemCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Unit(models.Model):
    name = models.CharField(max_length=50, unique=True)
    symbol = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Item(models.Model):
    class UnitChoices(models.TextChoices):
        PIECE = "piece", "Piece"
        BOX = "box", "Box"
        KG = "kg", "Kilogram"
        LITER = "liter", "Liter"

    name = models.CharField(max_length=100)
    sku = models.CharField(max_length=50, unique=True)
    barcode = models.CharField(max_length=64, unique=True, blank=True, null=True)
    category = models.CharField(max_length=100, blank=True, null=True)
    category_ref = models.ForeignKey(
        ItemCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="items"
    )
    description = models.TextField(blank=True, null=True)
    quantity = models.IntegerField(default=0, help_text="Current stock level")
    min_stock = models.PositiveIntegerField(default=5, help_text="Low stock threshold")
    unit = models.CharField(max_length=20, choices=UnitChoices.choices, default=UnitChoices.PIECE)
    base_unit = models.ForeignKey(
        Unit, on_delete=models.SET_NULL, null=True, blank=True, related_name="base_items"
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price per unit")
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Cost per unit")
    is_active = models.BooleanField(default=True)
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_items"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # -------------------------------
    # Phase 4 Additions
    # -------------------------------

    def is_low_stock(self):
        """Check if stock is low."""
        return self.quantity <= self.min_stock

    @property
    def margin_per_unit(self):
        return self.price - self.cost_price

    @property
    def stock_value(self):
        return self.quantity * self.cost_price

    @property
    def display_category(self):
        return self.category_ref.name if self.category_ref else (self.category or "-")

    @property
    def display_unit(self):
        return self.base_unit.name if self.base_unit else self.get_unit_display()

    @transaction.atomic
    def adjust_stock(self, amount: int, reason: str, user=None):
        """
        Safely adjust stock and log movement.
        :param amount: positive for increase, negative for decrease
        :param reason: string describing why
        :param user: user performing action (optional)
        """
        old_qty = self.quantity
        new_qty = old_qty + amount

        if new_qty < 0:
            raise ValidationError(f"Cannot reduce stock below 0 for {self.name} (SKU {self.sku}).")

        self.quantity = new_qty
        self.save()

        # Create stock movement log
        StockMovement.objects.create(
            item=self,
            change=amount,
            old_quantity=old_qty,
            new_quantity=new_qty,
            reason=reason,
            updated_by=user if user else None,
        )

    def __str__(self):
        return f"{self.name} ({self.sku})"

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Item"
        verbose_name_plural = "Items"


class StockMovement(models.Model):
    """Log every stock adjustment for audit/history."""
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="movements")
    change = models.IntegerField()  # +10 for add, -5 for remove
    old_quantity = models.IntegerField()
    new_quantity = models.IntegerField()
    reason = models.CharField(max_length=255, blank=True, null=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        sign = "+" if self.change > 0 else ""
        return f"{self.item.sku} {sign}{self.change} (New: {self.new_quantity})"


class SalePriceCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    markup_percent = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class InventorySetting(models.Model):
    default_min_stock = models.PositiveIntegerField(default=5)
    allow_negative_stock = models.BooleanField(default=False)
    auto_generate_barcode = models.BooleanField(default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Inventory Settings"


class OpeningStockEntry(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="opening_entries")
    quantity = models.PositiveIntegerField()
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class SalePriceAdjustmentVoucher(models.Model):
    voucher_no = models.CharField(max_length=30, unique=True)
    reason = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.voucher_no


class SalePriceAdjustmentLine(models.Model):
    voucher = models.ForeignKey(
        SalePriceAdjustmentVoucher, on_delete=models.CASCADE, related_name="lines"
    )
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    old_price = models.DecimalField(max_digits=10, decimal_places=2)
    new_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["id"]


class ItemUnitConversion(models.Model):
    """
    Defines how many base units are inside one selected unit for an item.
    Example: Piece=1, Carton=14.
    """
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="unit_conversions")
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="item_conversions")
    factor = models.PositiveIntegerField(help_text="How many base units in 1 selected unit")

    class Meta:
        ordering = ["unit__name"]
        constraints = [
            models.UniqueConstraint(fields=["item", "unit"], name="uniq_item_unit_conversion")
        ]

    def __str__(self):
        return f"{self.item.sku}: 1 {self.unit.name} = {self.factor} base"
