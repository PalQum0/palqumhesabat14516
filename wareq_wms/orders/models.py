from django.core.exceptions import ValidationError
from django.db import models, transaction

from customers.models import Customer
from inventory.models import Item, Unit, ItemUnitConversion
from suppliers.models import Supplier


class Order(models.Model):
    """
    Represents a sales or purchase order.

    - SALE orders are linked to a Customer.
    - PURCHASE orders are linked to a Supplier.
    - Status progression:
        PENDING -> PROCESSING -> COMPLETED / CANCELLED
    """

    ORDER_TYPES = (
        ("SALE", "Sale"),
        ("PURCHASE", "Purchase"),
    )

    STATUS_CHOICES = (
        ("PENDING", "Pending"),
        ("PROCESSING", "Processing"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    )

    order_type = models.CharField(max_length=10, choices=ORDER_TYPES)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total_amount(self):
        """Sum of all items inside this order."""
        return sum(item.total_price for item in self.items.all())

    def __str__(self):
        return f"Order #{self.id} - {self.order_type} ({self.status})"

    def can_be_deleted(self):
        """Completed orders cannot be deleted (data integrity)."""
        return self.status != "COMPLETED"

    def is_editable(self):
        """Allow editing only if order is still open."""
        return self.status in ["PENDING", "PROCESSING"]

    @transaction.atomic
    def apply_stock_changes(self):
        """
        Adjust stock when an order is completed.
        - SALE decreases stock.
        - PURCHASE increases stock.
        """
        for item in self.items.all():
            qty_in_base = item.quantity_in_base
            if self.order_type == "SALE":
                if item.item.quantity < qty_in_base:
                    raise ValidationError(
                        f"Not enough stock for {item.item.name}. "
                        f"Available: {item.item.quantity}, Required: {qty_in_base}"
                    )
                item.item.quantity -= qty_in_base
            elif self.order_type == "PURCHASE":
                item.item.quantity += qty_in_base
            item.item.save()

    def save(self, *args, **kwargs):
        """
        Custom save:
        - Prevent rollback from COMPLETED/CANCELLED.
        - Apply stock changes when marking COMPLETED.
        - Auto-post accounting journal entry on first completion.
        """
        should_post_accounting = False

        with transaction.atomic():
            if self.pk:
                old = Order.objects.get(pk=self.pk)

                if old.status in ["COMPLETED", "CANCELLED"] and old.status != self.status:
                    raise ValidationError(
                        f"Cannot change status from {old.status} back to {self.status}"
                    )

                if old.status != "COMPLETED" and self.status == "COMPLETED":
                    self.apply_stock_changes()
                    should_post_accounting = True

            super().save(*args, **kwargs)

            if should_post_accounting:
                from accounting.services import post_order_completion

                post_order_completion(self)


class OrderItem(models.Model):
    """
    Line item inside an Order.
    Always linked to a specific inventory Item.
    """

    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    unit = models.ForeignKey(Unit, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def total_price(self):
        """Line total = qty * price."""
        return self.quantity * self.price

    @property
    def conversion_factor(self):
        if not self.unit_id:
            return 1
        conv = ItemUnitConversion.objects.filter(item=self.item, unit=self.unit).first()
        return conv.factor if conv else 1

    @property
    def quantity_in_base(self):
        return self.quantity * self.conversion_factor

    def clean(self):
        if self.quantity <= 0:
            raise ValidationError("Quantity must be greater than zero.")

    def save(self, *args, **kwargs):
        """Auto-fill price from inventory if missing."""
        if not self.price:
            self.price = self.item.price
        if not self.unit_id and self.item.base_unit_id:
            self.unit = self.item.base_unit
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity} x {self.item.name} (Order {self.order.id})"
