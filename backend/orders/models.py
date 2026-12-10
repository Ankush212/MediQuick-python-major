"""Order, OrderItem and OrderDelivery models."""
import logging
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

logger = logging.getLogger("mediquick")

ORDER_STATUSES = [
    "Pending", "Confirmed", "Processing", "Packed",
    "Shipped", "Delivered", "Cancelled",
]


class Order(models.Model):
    STATUS_CHOICES = [(s, s) for s in ORDER_STATUSES]

    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, related_name="orders"
    )
    prescription = models.ForeignKey(
        "prescriptions.Prescription", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="orders",
    )
    order_number = models.CharField(max_length=30, unique=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="Pending"
    )
    subtotal = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)
    placed_at = models.DateTimeField(db_index=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-placed_at"]
        indexes = [
            models.Index(fields=["status", "placed_at"],
                         name="idx_order_status_date"),
            models.Index(fields=["customer", "placed_at"],
                         name="idx_order_customer_date"),
        ]

    def __str__(self):
        return self.order_number


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="items")
    medicine = models.ForeignKey(
        "medicines.Medicine", on_delete=models.PROTECT,
        related_name="order_items")
    # Batch actually dispensed (FEFO). Nullable for synthetic historical
    # test scenarios where a specific lot was not recorded.
    batch = models.ForeignKey(
        "batches.Batch", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="order_items")
    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["medicine"], name="idx_item_medicine"),
            models.Index(fields=["batch"], name="idx_item_batch"),
        ]

    def __str__(self):
        return f"{self.order.order_number} / {self.medicine.name} x{self.quantity}"


class OrderDelivery(models.Model):
    order = models.OneToOneField(
        Order, on_delete=models.CASCADE, related_name="delivery")
    courier = models.CharField(max_length=150, blank=True)
    tracking_number = models.CharField(max_length=80, blank=True)
    planned_delivery_date = models.DateField(null=True, blank=True)
    actual_delivery_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, default="In transit")

    class Meta:
        verbose_name_plural = "order deliveries"

    def __str__(self):
        return f"Delivery for {self.order.order_number}"

    @property
    def delivery_days(self):
        if self.actual_delivery_date is None:
            return None
        placed = self.order.placed_at.date()
        return (self.actual_delivery_date - placed).days
