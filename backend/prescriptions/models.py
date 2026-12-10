"""Prescription model with regex validation (RX-PUN-YYYY-NNNNNN)."""
import re
from datetime import date

from django.core.exceptions import ValidationError
from django.db import models

# RX-PUN-YYYY-NNNNNN  e.g. RX-PUN-2026-000123
PRESCRIPTION_RE = re.compile(r"^RX-PUN-\d{4}-\d{6}$")


def validate_prescription_number(value):
    if not PRESCRIPTION_RE.match(value or ""):
        raise ValidationError(
            "Invalid prescription number format. Expected RX-PUN-YYYY-NNNNNN "
            "(e.g. RX-PUN-2026-000123)."
        )


def prescription_is_valid(rx, customer_id=None):
    """Return (ok, reason) for a Prescription instance."""
    if rx is None:
        return False, "No prescription record linked to this order"
    if not PRESCRIPTION_RE.match(rx.prescription_number or ""):
        return False, "Invalid prescription number format"
    if rx.status != "Verified":
        return False, f"Prescription is not verified (status={rx.status})"
    if rx.expiry_date and rx.expiry_date < date.today():
        return False, "Prescription has expired"
    if customer_id is not None and rx.customer_id != customer_id:
        return False, "Prescription belongs to a different customer"
    return True, "Valid"


class Prescription(models.Model):
    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Verified", "Verified"),
        ("Rejected", "Rejected"),
    ]

    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.CASCADE,
        related_name="prescriptions",
    )
    prescription_number = models.CharField(
        max_length=30, unique=True,
        validators=[validate_prescription_number],
    )
    doctor_name = models.CharField(max_length=200)
    issue_date = models.DateField()
    expiry_date = models.DateField()
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="Pending"
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-issue_date"]
        indexes = [
            models.Index(fields=["status", "customer"],
                         name="idx_rx_status_customer"),
            models.Index(fields=["expiry_date"], name="idx_rx_expiry"),
        ]

    def __str__(self):
        return self.prescription_number

    @property
    def is_expired(self):
        return self.expiry_date < date.today()
