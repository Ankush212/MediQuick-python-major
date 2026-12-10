"""Medicine catalogue models: Category and Medicine (3NF)."""
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Medicine(models.Model):
    STATUS_CHOICES = [
        ("Active", "Active"),
        ("Inactive", "Inactive"),
        ("Discontinued", "Discontinued"),
    ]

    name = models.CharField(max_length=200)
    generic_name = models.CharField(max_length=200, blank=True)
    brand = models.CharField(max_length=150, blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="medicines"
    )
    description = models.TextField(blank=True)
    manufacturer = models.CharField(max_length=200, blank=True)
    prescription_required = models.BooleanField(default=False)
    unit_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    min_stock_level = models.PositiveIntegerField(default=10)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="Active"
    )
    sku = models.CharField(max_length=50, unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "brand", "generic_name"],
                name="uniq_medicine_name_brand_generic",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gt=0),
                name="medicine_unit_price_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["category", "status"], name="idx_med_cat_status"),
            models.Index(fields=["prescription_required"], name="idx_med_rxreq"),
        ]

    def __str__(self):
        return self.name

    @property
    def current_stock(self):
        total = self.batches.aggregate(s=Sum("quantity"))["s"]
        return total or 0

    @property
    def is_low_stock(self):
        return self.current_stock <= self.min_stock_level
