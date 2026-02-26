from django.conf import settings
from django.db import models

class Customer(models.Model):
    """
    Customer model representing clients in the system.
    Includes audit timestamps (created_at, updated_at).
    """

    SEGMENT_CHOICES = (
        ("VIP", "VIP"),
        ("REGULAR", "Regular"),
        ("BLOCKED", "Blocked"),
    )

    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True, db_index=True)  # enforce unique email
    phone = models.CharField(max_length=20, blank=True, null=True, db_index=True)
    address = models.TextField(blank=True, null=True)
    category = models.ForeignKey(
        "CustomerCategory",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customers",
    )
    level = models.ForeignKey(
        "CustomerLevel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customers",
    )
    card_type = models.ForeignKey(
        "CustomerCardType",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customers",
    )

    # 🔽 Phase 4 additions
    segment = models.CharField(max_length=20, choices=SEGMENT_CHOICES, default="REGULAR")
    notes = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True, help_text="When this customer was first added.")
    updated_at = models.DateTimeField(auto_now=True, help_text="Last time this customer record was updated.")

    def deactivate(self):
        self.is_active = False
        self.save(update_fields=["is_active", "updated_at"])

    def reactivate(self):
        self.is_active = True
        self.save(update_fields=["is_active", "updated_at"])

    def __str__(self):
        return f"{self.name} ({self.email})"

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Customer"
        verbose_name_plural = "Customers"


class CustomerCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class CustomerLevel(models.Model):
    name = models.CharField(max_length=100, unique=True)
    priority = models.PositiveIntegerField(default=1)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["priority", "name"]

    def __str__(self):
        return self.name


class CustomerCardType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class CustomerBalanceEntry(models.Model):
    ENTRY_OPENING = "opening"
    ENTRY_ADJUSTMENT = "adjustment"
    ENTRY_TYPES = (
        (ENTRY_OPENING, "Opening Balance"),
        (ENTRY_ADJUSTMENT, "Adjustment"),
    )

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="balance_entries")
    entry_type = models.CharField(max_length=20, choices=ENTRY_TYPES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.customer.name} {self.entry_type}: {self.amount}"
