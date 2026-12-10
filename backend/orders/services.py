"""Order creation service: atomic, FEFO, prescription-validated."""
import logging
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from batches.models import Batch
from customers.models import Customer
from medicines.models import Medicine
from orders.models import Order, OrderItem
from prescriptions.models import Prescription, prescription_is_valid

logger = logging.getLogger("mediquick")


class OrderValidationError(Exception):
    pass


@transaction.atomic
def create_order(customer_id, items, prescription_id=None, notes=""):
    """
    items: list of {"medicine_id": int, "quantity": int}
    Raises OrderValidationError on any business-rule failure; the atomic
    block guarantees full rollback (no partial stock deduction).
    """
    try:
        customer = Customer.objects.get(pk=customer_id)
    except Customer.DoesNotExist as exc:
        raise OrderValidationError("Customer not found.") from exc

    if not items:
        raise OrderValidationError("Order must contain at least one item.")

    prescription = None
    if prescription_id:
        try:
            prescription = Prescription.objects.select_related("customer").get(
                pk=prescription_id)
        except Prescription.DoesNotExist as exc:
            raise OrderValidationError("Prescription not found.") from exc

    # Validate prescription up-front if any item needs one.
    needs_rx_medicines = []
    prepared = []  # (medicine, quantity)
    for raw in items:
        med_id = raw.get("medicine_id") or raw.get("medicine")
        qty = raw.get("quantity")
        if not med_id or not qty or int(qty) < 1:
            raise OrderValidationError(
                "Each item requires a medicine and a quantity >= 1.")
        try:
            medicine = Medicine.objects.get(pk=med_id)
        except Medicine.DoesNotExist as exc:
            raise OrderValidationError(
                f"Medicine id {med_id} not found.") from exc
        if medicine.status != "Active":
            raise OrderValidationError(
                f"Medicine '{medicine.name}' is not active.")
        prepared.append((medicine, int(qty)))
        if medicine.prescription_required:
            needs_rx_medicines.append(medicine)

    if needs_rx_medicines:
        ok, reason = prescription_is_valid(prescription, customer_id)
        if not ok:
            names = ", ".join(m.name for m in needs_rx_medicines)
            raise OrderValidationError(
                f"Prescription required for: {names}. {reason}.")

    # Create order first (inside atomic block).
    order_number = f"MQ-{timezone.now():%Y%m%d%H%M%S}-{customer_id}"
    # Ensure uniqueness under rapid creation.
    base = order_number
    suffix = 1
    while Order.objects.filter(order_number=order_number).exists():
        suffix += 1
        order_number = f"{base}-{suffix}"

    order = Order.objects.create(
        customer=customer,
        prescription=prescription,
        order_number=order_number,
        status="Pending",
        subtotal=Decimal("0.00"),
        total=Decimal("0.00"),
        notes=notes or "",
        placed_at=timezone.now(),
    )

    subtotal = Decimal("0.00")
    today = date.today()
    for medicine, qty in prepared:
        remaining = qty
        # FEFO: earliest-expiring eligible batches first. Expired batches
        # and batches with unknown (quarantined) expiry are never dispensed.
        batches = (
            Batch.objects.select_for_update()
            .filter(
                medicine=medicine,
                quantity__gt=0,
                expiry_date__isnull=False,
                expiry_date__gte=today,
            )
            .order_by("expiry_date", "id")
        )
        allocated = []
        for batch in batches:
            if remaining <= 0:
                break
            take = min(batch.quantity, remaining)
            allocated.append((batch, take))
            remaining -= take
        if remaining > 0:
            raise OrderValidationError(
                f"Insufficient stock for '{medicine.name}': "
                f"requested {qty}, available {qty - remaining}.")

        # If the medicine needs a prescription we already validated it.
        # Never allow an expired batch to be dispatched (filtered above).
        _ = time, datetime  # kept for clarity of date handling below
        for batch, take in allocated:
            if batch.expiry_date < today:
                raise OrderValidationError(
                    f"Batch {batch.batch_number} is expired and cannot "
                    "be dispatched.")
            batch.quantity -= take
            batch.save(update_fields=["quantity", "updated_at"])
            unit_price = medicine.unit_price
            line_total = unit_price * take
            OrderItem.objects.create(
                order=order, medicine=medicine, batch=batch,
                quantity=take, unit_price=unit_price,
                total_price=line_total,
            )
            subtotal += line_total

    order.subtotal = subtotal
    order.total = subtotal
    order.save(update_fields=["subtotal", "total", "updated_at"])
    logger.info("Order %s created for customer %s total %s",
                order.order_number, customer_id, subtotal)
    return order


def cancel_order(order):
    """Cancel a non-delivered order and restore FEFO batch quantities."""
    if order.status in ("Delivered", "Cancelled"):
        raise OrderValidationError(
            f"Order in status '{order.status}' cannot be cancelled.")
    with transaction.atomic():
        for item in order.items.select_related("batch").all():
            if item.batch_id:
                batch = Batch.objects.select_for_update().get(pk=item.batch_id)
                batch.quantity += item.quantity
                batch.save(update_fields=["quantity", "updated_at"])
        order.status = "Cancelled"
        order.save(update_fields=["status", "updated_at"])
    return order


def future_delivery_business_days(order_date, days=3):
    """Estimated delivery date skipping Sundays (simple business rule)."""
    d = order_date + timedelta(days=days)
    while d.weekday() == 6:
        d += timedelta(days=1)
    return d
