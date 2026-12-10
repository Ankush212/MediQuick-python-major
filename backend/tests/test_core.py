"""Database, FK enforcement, CRUD, prescription regex, order rules."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import connection

from batches.models import Batch
from orders.models import Order
from orders.services import OrderValidationError, create_order
from prescriptions.models import Prescription


@pytest.mark.django_db
class TestDatabase:
    def test_sqlite_foreign_keys_enabled(self):
        with connection.cursor() as cur:
            cur.execute("PRAGMA foreign_keys")
            assert cur.fetchone()[0] == 1

    @pytest.mark.django_db(transaction=True)
    def test_foreign_key_rejects_bad_medicine_reference(self, basic_data):
        # transaction=True so SQLite's deferred FK check fires on commit
        # (inside a TestCase atomic block it would only surface at teardown).
        from django.db import IntegrityError as DjangoIntegrityError
        with pytest.raises(DjangoIntegrityError):
            Batch.objects.create(
                medicine_id=999999, batch_number="BAD-FK", quantity=1,
                purchase_price=Decimal("1"), selling_price=Decimal("2"))


@pytest.mark.django_db
class TestCrud:
    def test_medicine_crud(self, api_client, basic_data):
        resp = api_client.post("/api/medicines/", {
            "name": "NewMed 10mg Tablet", "generic_name": "NewMed",
            "brand": "B", "category": basic_data["category"].id,
            "unit_price": "10.00", "min_stock_level": 3,
            "status": "Active", "sku": "NEW-1",
        }, format="json")
        assert resp.status_code == 201
        med_id = resp.data["id"]
        resp = api_client.patch(f"/api/medicines/{med_id}/",
                                {"unit_price": "12.50"}, format="json")
        assert resp.status_code == 200
        assert str(resp.data["unit_price"]) == "12.50"
        assert api_client.delete(f"/api/medicines/{med_id}/"
                                 ).status_code == 204

    def test_customer_crud(self, api_client, basic_data):
        resp = api_client.post("/api/customers/", {
            "name": "New Person", "email": "newperson@example.in",
            "city": "Pune"}, format="json")
        assert resp.status_code == 201
        resp = api_client.patch(
            f"/api/customers/{resp.data['id']}/",
            {"city": "Mumbai"}, format="json")
        assert resp.data["city"] == "Mumbai"

    def test_batch_crud(self, api_client, basic_data):
        resp = api_client.post("/api/batches/", {
            "medicine": basic_data["otc"].id,
            "batch_number": "NEW-BATCH-1", "quantity": 15,
            "purchase_price": "30.00", "selling_price": "55.00",
            "expiry_date": str(basic_data["today"] + timedelta(days=365)),
        }, format="json")
        assert resp.status_code == 201


@pytest.mark.django_db
class TestPrescriptionValidation:
    def test_regex_accepts_valid_number(self, basic_data):
        rx = Prescription(
            customer=basic_data["customer"],
            prescription_number="RX-PUN-2026-999999",
            doctor_name="Dr X",
            issue_date=basic_data["today"],
            expiry_date=basic_data["today"] + timedelta(days=30))
        rx.full_clean(exclude=["customer"])
        rx.save()

    @pytest.mark.parametrize("bad", [
        "RX-PUN-26-000001", "rx-pun-2026-000001", "RX-2026-000001",
        "RX-PUN-2026-1", "RX-PUN-20261-000001", "", "PRESCRIPTION1",
    ])
    def test_regex_rejects_invalid_numbers(self, basic_data, bad):
        rx = Prescription(
            customer=basic_data["customer"], prescription_number=bad,
            doctor_name="Dr X", issue_date=basic_data["today"],
            expiry_date=basic_data["today"] + timedelta(days=30))
        with pytest.raises(ValidationError):
            rx.full_clean(exclude=["customer"])

    def test_duplicate_prescription_number_rejected(self, basic_data):
        with pytest.raises(Exception):
            Prescription.objects.create(
                customer=basic_data["customer"],
                prescription_number="RX-PUN-2026-000001",
                doctor_name="Dr Dup",
                issue_date=basic_data["today"],
                expiry_date=basic_data["today"] + timedelta(days=30))

    def test_api_rejects_bad_prescription_format(self, api_client,
                                                 basic_data):
        resp = api_client.post("/api/prescriptions/", {
            "customer": basic_data["customer"].id,
            "prescription_number": "BAD-123", "doctor_name": "Dr X",
            "issue_date": str(basic_data["today"]),
            "expiry_date": str(basic_data["today"] + timedelta(days=30)),
            "status": "Pending",
        }, format="json")
        assert resp.status_code == 400


@pytest.mark.django_db
class TestOrderRules:
    def test_otc_order_reduces_stock_fefo(self, basic_data):
        order = create_order(
            basic_data["customer"].id,
            [{"medicine_id": basic_data["otc"].id, "quantity": 12}])
        assert order.total == Decimal("600.00")  # 12 x 50.00
        basic_data["batch_a"].refresh_from_db()
        basic_data["batch_b"].refresh_from_db()
        # FEFO: earliest expiry (A, 10 units) drained first, then 2 from B
        assert basic_data["batch_a"].quantity == 0
        assert basic_data["batch_b"].quantity == 18
        batches_used = {i.batch_id for i in order.items.all()}
        assert batches_used == {basic_data["batch_a"].id,
                                basic_data["batch_b"].id}

    def test_insufficient_stock_rolls_back(self, basic_data):
        with pytest.raises(OrderValidationError):
            create_order(
                basic_data["customer"].id,
                [{"medicine_id": basic_data["otc"].id, "quantity": 999}])
        assert Order.objects.count() == 0
        basic_data["batch_a"].refresh_from_db()
        assert basic_data["batch_a"].quantity == 10  # untouched

    def test_expired_batch_is_never_allocated(self, basic_data):
        # Rx medicine has an expired batch of 50 and a valid batch of 30.
        order = create_order(
            basic_data["customer"].id,
            [{"medicine_id": basic_data["rx_med"].id, "quantity": 5}],
            prescription_id=basic_data["verified_rx"].id)
        used = {i.batch.batch_number for i in order.items.all()}
        assert used == {"TEST-RX"}
        basic_data["expired_batch"].refresh_from_db()
        assert basic_data["expired_batch"].quantity == 50

    def test_rx_medicine_without_prescription_rejected(self, basic_data):
        with pytest.raises(OrderValidationError):
            create_order(
                basic_data["customer"].id,
                [{"medicine_id": basic_data["rx_med"].id, "quantity": 1}])

    def test_pending_prescription_rejected(self, basic_data):
        with pytest.raises(OrderValidationError):
            create_order(
                basic_data["customer"].id,
                [{"medicine_id": basic_data["rx_med"].id, "quantity": 1}],
                prescription_id=basic_data["pending_rx"].id)

    def test_expired_prescription_rejected(self, basic_data):
        with pytest.raises(OrderValidationError):
            create_order(
                basic_data["customer"].id,
                [{"medicine_id": basic_data["rx_med"].id, "quantity": 1}],
                prescription_id=basic_data["expired_rx"].id)

    def test_other_customers_prescription_rejected(self, basic_data):
        with pytest.raises(OrderValidationError):
            create_order(
                basic_data["other_customer"].id,
                [{"medicine_id": basic_data["rx_med"].id, "quantity": 1}],
                prescription_id=basic_data["verified_rx"].id)

    def test_verified_prescription_accepted(self, basic_data):
        order = create_order(
            basic_data["customer"].id,
            [{"medicine_id": basic_data["rx_med"].id, "quantity": 2}],
            prescription_id=basic_data["verified_rx"].id)
        assert order.items.count() == 1
        assert order.total == Decimal("240.00")

    def test_unknown_customer_rejected(self, basic_data):
        with pytest.raises(OrderValidationError):
            create_order(999999,
                         [{"medicine_id": basic_data["otc"].id,
                           "quantity": 1}])

    def test_cancel_restores_stock(self, basic_data, api_client):
        order = create_order(
            basic_data["customer"].id,
            [{"medicine_id": basic_data["otc"].id, "quantity": 4}])
        resp = api_client.patch(f"/api/orders/{order.id}/status/",
                                {"status": "Cancelled"}, format="json")
        assert resp.status_code == 200
        basic_data["batch_a"].refresh_from_db()
        assert basic_data["batch_a"].quantity == 10
