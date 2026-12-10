"""Batch (stock lot) and Supplier models."""
from datetime import date
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Supplier(models.Model):
    name = models.CharField(max_length=200, unique=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, default="Pune")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Batch(models.Model):
    medicine = models.ForeignKey(
        "medicines.Medicine", on_delete=models.CASCADE, related_name="batches"
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="batches",
    )
    batch_number = models.CharField(max_length=60, unique=True)
    manufacturing_date = models.DateField(null=True, blank=True)
    # Nullable ONLY for quarantined raw records whose expiry cannot be
    # established. Such batches are never sellable (FEFO excludes them).
    expiry_date = models.DateField(null=True, blank=True)
    quantity = models.PositiveIntegerField(default=0)
    purchase_price = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    selling_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["expiry_date", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0), name="batch_qty_non_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(selling_price__gt=0),
                name="batch_selling_price_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["expiry_date"], name="idx_batch_expiry"),
            models.Index(fields=["medicine", "expiry_date"],
                         name="idx_batch_med_expiry"),
        ]

    def __str__(self):
        return f"{self.batch_number} ({self.medicine.name})"

    @property
    def is_expired(self):
        return self.expiry_date is not None and self.expiry_date < date.today()

    @property
    def days_to_expiry(self):
        if self.expiry_date is None:
            return None
        return (self.expiry_date - date.today()).days

    @property
    def expiry_status(self):
        if self.expiry_date is None:
            return "Unknown (quarantined)"
        days = self.days_to_expiry
        if days < 0:
            return "Expired"
        if days <= 30:
            return "Expiring within 30 days"
        if days <= 60:
            return "Expiring within 60 days"
        return "OK"
