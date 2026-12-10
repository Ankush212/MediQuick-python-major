"""Live API smoke test against http://127.0.0.1:8000."""
import requests

BASE = "http://127.0.0.1:8000/api"
s = requests.Session()
r = s.post(f"{BASE}/auth/login/", json={"username": "admin",
                                        "password": "admin123"},
           timeout=15)
print("login", r.status_code)
token = r.json()["token"]
s.headers["Authorization"] = f"Token {token}"

for path in [
    "/analytics/dashboard/",
    "/medicines/?page_size=2",
    "/batches/?page_size=2",
    "/customers/?page_size=2",
    "/prescriptions/?page_size=2",
    "/orders/?page_size=2",
    "/analytics/compliance/",
    "/analytics/holidays/",
    "/analytics/sales/",
    "/analytics/inventory/",
    "/analytics/expiry/",
]:
    resp = s.get(BASE + path, timeout=30)
    body = str(resp.json())[:220]
    print(path, resp.status_code, body.replace("\n", " "))

# Order creation: pick an OTC medicine with stock, expect 201
meds = s.get(f"{BASE}/medicines/", params={
    "prescription_required": "false", "stock_status": "in_stock",
    "page_size": 5}).json()["results"]
cust = s.get(f"{BASE}/customers/", params={"page_size": 1}).json()["results"][0]
med = meds[0]
resp = s.post(f"{BASE}/orders/", json={
    "customer": cust["id"],
    "items": [{"medicine_id": med["id"], "quantity": 1}]}, timeout=30)
print("create OTC order", resp.status_code, str(resp.json())[:300])

# Rx medicine without prescription must be rejected with 400 + rollback
rxmeds = s.get(f"{BASE}/medicines/", params={
    "prescription_required": "true", "stock_status": "in_stock",
    "page_size": 5}).json()["results"]
rxmed = rxmeds[0]
resp = s.post(f"{BASE}/orders/", json={
    "customer": cust["id"],
    "items": [{"medicine_id": rxmed["id"], "quantity": 1}]}, timeout=30)
print("create Rx order without Rx (expect 400)", resp.status_code,
      str(resp.json())[:300])

# Oversell must be rejected
resp = s.post(f"{BASE}/orders/", json={
    "customer": cust["id"],
    "items": [{"medicine_id": med["id"], "quantity": 999999}]}, timeout=30)
print("oversell (expect 400)", resp.status_code, str(resp.json())[:200])
