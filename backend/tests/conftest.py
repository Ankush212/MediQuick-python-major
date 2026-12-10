"""Shared test fixtures with small, deterministic in-memory data."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from batches.models import Batch, Supplier
from customers.models import Customer
from medicines.models import Category, Medicine
from prescriptions.models import Prescription


@pytest.fixture
def user(db):
    User = get_user_model()
    return User.objects.create_user(username="tester", password="testpass1")


@pytest.fixture
def api_client(user):
    from rest_framework.test import APIClient
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def basic_data(db):
    today = date.today()
    category = Category.objects.create(name="Analgesic")
    otc = Medicine.objects.create(
        name="TestParacetamol 500mg Tablet", generic_name="Paracetamol",
        brand="TestBrand", category=category,
        prescription_required=False, unit_price=Decimal("50.00"),
        min_stock_level=5, sku="T-OTC-1")
    rx_med = Medicine.objects.create(
        name="TestAntibiotic 250mg Capsule", generic_name="Amoxicillin",
        brand="TestBrand", category=category,
        prescription_required=True, unit_price=Decimal("120.00"),
        min_stock_level=5, sku="T-RX-1")
    supplier = Supplier.objects.create(name="Test Supplier Pune")
    # FEFO: batch A expires sooner than batch B
    batch_a = Batch.objects.create(
        medicine=otc, supplier=supplier, batch_number="TEST-A",
        manufacturing_date=today - timedelta(days=100),
        expiry_date=today + timedelta(days=30), quantity=10,
        purchase_price=Decimal("30.00"), selling_price=Decimal("50.00"))
    batch_b = Batch.objects.create(
        medicine=otc, supplier=supplier, batch_number="TEST-B",
        manufacturing_date=today - timedelta(days=50),
        expiry_date=today + timedelta(days=300), quantity=20,
        purchase_price=Decimal("32.00"), selling_price=Decimal("50.00"))
    expired_batch = Batch.objects.create(
        medicine=rx_med, supplier=supplier, batch_number="TEST-EXP",
        manufacturing_date=today - timedelta(days=400),
        expiry_date=today - timedelta(days=5), quantity=50,
        purchase_price=Decimal("80.00"), selling_price=Decimal("120.00"))
    rx_batch = Batch.objects.create(
        medicine=rx_med, supplier=supplier, batch_number="TEST-RX",
        manufacturing_date=today - timedelta(days=50),
        expiry_date=today + timedelta(days=200), quantity=30,
        purchase_price=Decimal("80.00"), selling_price=Decimal("120.00"))
    customer = Customer.objects.create(
        name="Test Customer", email="testcustomer@example.in",
        phone="9700000000", city="Pune", postal_code="411001")
    other_customer = Customer.objects.create(
        name="Other Customer", email="other@example.in", city="Pune")
    verified_rx = Prescription.objects.create(
        customer=customer, prescription_number="RX-PUN-2026-000001",
        doctor_name="Dr Test", issue_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=90), status="Verified")
    pending_rx = Prescription.objects.create(
        customer=customer, prescription_number="RX-PUN-2026-000002",
        doctor_name="Dr Test", issue_date=today - timedelta(days=5),
        expiry_date=today + timedelta(days=90), status="Pending")
    expired_rx = Prescription.objects.create(
        customer=customer, prescription_number="RX-PUN-2026-000003",
        doctor_name="Dr Test", issue_date=today - timedelta(days=200),
        expiry_date=today - timedelta(days=10), status="Verified")
    return {
        "category": category, "otc": otc, "rx_med": rx_med,
        "supplier": supplier, "batch_a": batch_a, "batch_b": batch_b,
        "expired_batch": expired_batch, "rx_batch": rx_batch,
        "customer": customer, "other_customer": other_customer,
        "verified_rx": verified_rx, "pending_rx": pending_rx,
        "expired_rx": expired_rx, "today": today,
    }
