"""API endpoints, auth permissions, compliance view, ETL, cleaning."""
import pandas as pd
import pytest
from django.db import connection
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from etl.cleaning import clean_medicines
from etl.models import Holiday
from etl.pipeline import run_pipeline
from etl.transform import transform_holidays
from orders.services import create_order


@pytest.mark.django_db
class TestAuthAndPermissions:
    def test_unauthenticated_api_access_denied(self):
        client = APIClient()
        assert client.get("/api/medicines/").status_code == 401

    def test_login_with_wrong_password(self, user):
        client = APIClient()
        resp = client.post("/api/auth/login/",
                           {"username": "tester", "password": "wrong"},
                           format="json")
        assert resp.status_code == 401

    def test_login_and_profile_with_token(self, user):
        client = APIClient()
        resp = client.post("/api/auth/login/",
                           {"username": "tester", "password": "testpass1"},
                           format="json")
        assert resp.status_code == 200
        assert "token" in resp.data
        client.credentials(
            HTTP_AUTHORIZATION=f"Token {resp.data['token']}")
        profile = client.get("/api/auth/profile/")
        assert profile.status_code == 200
        assert profile.data["username"] == "tester"

    def test_logout_invalidates_token(self, user):
        token = Token.objects.create(user=user)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        assert client.post("/api/auth/logout/").status_code == 200
        assert not Token.objects.filter(user=user).exists()


@pytest.mark.django_db
class TestApiEndpoints:
    def test_dashboard_endpoint(self, api_client, basic_data):
        resp = api_client.get("/api/analytics/dashboard/")
        assert resp.status_code == 200
        assert resp.data["total_medicines"] >= 2
        assert "monthly_sales" in resp.data

    def test_medicines_search_and_pagination(self, api_client, basic_data):
        resp = api_client.get("/api/medicines/?search=Paracetamol")
        assert resp.status_code == 200
        assert resp.data["count"] >= 1
        assert "results" in resp.data

    def test_orders_endpoint_create_and_list(self, api_client, basic_data):
        resp = api_client.post("/api/orders/", {
            "customer": basic_data["customer"].id,
            "items": [{"medicine_id": basic_data["otc"].id, "quantity": 2}],
        }, format="json")
        assert resp.status_code == 201
        assert resp.data["items"][0]["batch_number"] == "TEST-A"
        listing = api_client.get("/api/orders/")
        assert listing.data["count"] == 1

    def test_prescription_verify_endpoint(self, api_client, basic_data):
        rx = basic_data["pending_rx"]
        resp = api_client.post(f"/api/prescriptions/{rx.id}/verify/")
        assert resp.status_code == 200
        assert resp.data["status"] == "Verified"

    def test_prescription_reject_endpoint(self, api_client, basic_data):
        rx = basic_data["verified_rx"]
        resp = api_client.post(f"/api/prescriptions/{rx.id}/reject/")
        assert resp.status_code == 200
        assert resp.data["status"] == "Rejected"

    def test_analytics_endpoints(self, api_client, basic_data):
        for path in ["/api/analytics/sales/", "/api/analytics/inventory/",
                     "/api/analytics/expiry/", "/api/analytics/compliance/",
                     "/api/analytics/holidays/"]:
            assert api_client.get(path).status_code == 200, path


@pytest.mark.django_db
class TestComplianceView:
    def test_view_flags_unlinked_rx_sale(self, basic_data):
        # Direct ORM creation bypasses service validation to simulate a
        # historical violation; the SQL view must still detect it.
        from orders.models import Order, OrderItem
        from django.utils import timezone
        order = Order.objects.create(
            customer=basic_data["customer"], order_number="HIST-1",
            status="Delivered", subtotal=120, total=120,
            placed_at=timezone.now())
        OrderItem.objects.create(
            order=order, medicine=basic_data["rx_med"], batch=None,
            quantity=1, unit_price=120, total_price=120)
        with connection.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM "
                "prescription_compliance_violations")
            assert cur.fetchone()[0] >= 1
            cur.execute(
                "SELECT violation_reason FROM "
                "prescription_compliance_violations WHERE order_id = %s",
                [order.id])
            assert cur.fetchone()[0].startswith(
                "No prescription record")

    def test_view_clean_for_valid_order(self, basic_data):
        create_order(
            basic_data["customer"].id,
            [{"medicine_id": basic_data["rx_med"].id, "quantity": 1}],
            prescription_id=basic_data["verified_rx"].id)
        with connection.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM "
                "prescription_compliance_violations")
            assert cur.fetchone()[0] == 0

    def test_compliance_api_shape(self, api_client, basic_data):
        resp = api_client.get("/api/analytics/compliance/")
        assert resp.status_code == 200
        for key in ["total_prescription_only_sold",
                    "sold_with_valid_prescription",
                    "sold_without_valid_prescription",
                    "compliance_percentage", "violations"]:
            assert key in resp.data


@pytest.mark.django_db
class TestEtl:
    def test_transform_deduplicates(self):
        raw = [
            {"date": "2026-01-26", "localName": "गणतंत्र दिवस",
             "name": "Republic Day", "countryCode": "IN", "global": True,
             "counties": None},
            {"date": "2026-01-26", "localName": "गणतंत्र दिवस",
             "name": "Republic Day", "countryCode": "IN", "global": True,
             "counties": None},
        ]
        df = transform_holidays(raw)
        assert len(df) == 1

    def test_etl_fallback_is_idempotent(self):
        first = run_pipeline(use_fallback=True)
        count_after_first = Holiday.objects.count()
        second = run_pipeline(use_fallback=True)
        assert Holiday.objects.count() == count_after_first
        assert first["rows"] > 0
        assert second["created"] == 0


class TestCleaning:
    def test_cleaning_pipeline(self):
        raw = pd.DataFrame([
            {"medicine_name": " paracetamol 500mg", "brand": " mediONE ",
             "generic_name": "paracetamol", "category": "analgesic",
             "batch_number": "B1", "manufacturing_date": "01/06/2026",
             "expiry_date": "2027-06-01", "quantity": "10",
             "unit_price": "25.5", "prescription_required": "No"},
            {"medicine_name": "PARACETAMOL 500mg", "brand": "MEDIONE",
             "generic_name": "Paracetamol", "category": "Analgesic",
             "batch_number": "B1", "manufacturing_date": "2026-06-01",
             "expiry_date": "01/06/2027", "quantity": "10",
             "unit_price": "25.5", "prescription_required": "No"},
            {"medicine_name": "Ibuprofen 200mg", "brand": "X",
             "generic_name": "Ibuprofen", "category": "Analgesic",
             "batch_number": "B2", "manufacturing_date": "2026-01-01",
             "expiry_date": "", "quantity": "5", "unit_price": "40",
             "prescription_required": "Yes"},
            {"medicine_name": "BadQty 10mg", "brand": "X",
             "generic_name": "Bad", "category": "Other",
             "batch_number": "B3", "manufacturing_date": "2026-01-01",
             "expiry_date": "2027-01-01", "quantity": "-3",
             "unit_price": "10", "prescription_required": "No"},
        ])
        cleaned, quarantined, report = clean_medicines(raw)
        assert report["input_rows"] == 4
        assert report["duplicates_removed"] == 1
        assert len(cleaned) == 1
        assert cleaned.iloc[0]["medicine_name"] == "Paracetamol 500Mg"
        assert cleaned.iloc[0]["revenue"] == 255.0
        assert {"days_until_expiry", "expiry_status", "stock_status",
                "order_month", "is_prescription_required"} <= set(
                    cleaned.columns)
        # missing-expiry and invalid-qty rows quarantined, never invented
        assert len(quarantined) == 2
        assert set(quarantined["quarantine_reason"]) == {
            "Missing/unparseable expiry date", "Invalid quantity"}
