"""MediQuick menu-driven CLI (Python OOP + sqlite3, parameterised SQL).

Usage (from backend/):
    python -m management.cli
or:
    python management/cli.py

All queries use parameterised SQL. Prescription numbers are validated
with the same RX-PUN-YYYY-NNNNNN regex as the web API.
"""
import logging
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "db.sqlite3"
PRESCRIPTION_RE = re.compile(r"^RX-PUN-\d{4}-\d{6}$")

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("mediquick.cli")


def valid_prescription_number(value):
    return bool(PRESCRIPTION_RE.match(value or ""))


class DatabaseManager:
    """Context-manager wrapper around a sqlite3 connection."""

    def __init__(self, db_path=DB_PATH):
        self.db_path = str(db_path)

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def __enter__(self):
        self.conn = self.connect()
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()
            logger.error("Rolled back due to error: %s", exc)
        self.conn.close()
        return False


class BaseManager:
    entity = ""

    def __init__(self, db):
        self.db = db

    def list_all(self, limit=20):
        cur = self.db.execute(
            f"SELECT * FROM {self.entity} ORDER BY id LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]

    def search(self, column, term):
        cur = self.db.execute(
            f"SELECT * FROM {self.entity} WHERE {column} LIKE ? LIMIT 50",
            (f"%{term}%",))
        return [dict(r) for r in cur.fetchall()]


class MedicineManager(BaseManager):
    entity = "medicines_medicine"

    def create(self, data):
        cur = self.db.execute(
            "INSERT INTO medicines_medicine "
            "(name, generic_name, brand, category_id, description, "
            "manufacturer, prescription_required, unit_price, "
            "min_stock_level, status, sku, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), "
            "datetime('now'))",
            (data["name"], data.get("generic_name", ""),
             data.get("brand", ""), data["category_id"],
             data.get("description", ""), data.get("manufacturer", ""),
             1 if data.get("prescription_required") else 0,
             data["unit_price"], data.get("min_stock_level", 10),
             data.get("status", "Active"), data.get("sku", "")))
        return cur.lastrowid

    def delete(self, med_id):
        self.db.execute(
            "DELETE FROM medicines_medicine WHERE id = ?", (med_id,))


class BatchManager(BaseManager):
    entity = "batches_batch"

    def create(self, data):
        cur = self.db.execute(
            "INSERT INTO batches_batch "
            "(medicine_id, supplier_id, batch_number, manufacturing_date, "
            "expiry_date, quantity, purchase_price, selling_price, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, "
            "datetime('now'), datetime('now'))",
            (data["medicine_id"], data.get("supplier_id"),
             data["batch_number"], data.get("manufacturing_date"),
             data.get("expiry_date"), data["quantity"],
             data.get("purchase_price", 0), data["selling_price"]))
        return cur.lastrowid

    def expiring(self, days=30):
        cur = self.db.execute(
            "SELECT b.*, m.name AS medicine_name FROM batches_batch b "
            "JOIN medicines_medicine m ON m.id = b.medicine_id "
            "WHERE b.expiry_date IS NOT NULL AND b.expiry_date <= "
            "date('now', ?) ORDER BY b.expiry_date LIMIT 50", (f"+{days} days",))
        return [dict(r) for r in cur.fetchall()]


class CustomerManager(BaseManager):
    entity = "customers_customer"

    def create(self, data):
        cur = self.db.execute(
            "INSERT INTO customers_customer "
            "(name, email, phone, address, city, postal_code, created_at, "
            "updated_at) VALUES (?, ?, ?, ?, ?, ?, datetime('now'), "
            "datetime('now'))",
            (data["name"], data["email"], data.get("phone", ""),
             data.get("address", ""), data.get("city", "Pune"),
             data.get("postal_code", "")))
        return cur.lastrowid

    def orders_for(self, customer_id):
        cur = self.db.execute(
            "SELECT * FROM orders_order WHERE customer_id = ? "
            "ORDER BY placed_at DESC", (customer_id,))
        return [dict(r) for r in cur.fetchall()]


class PrescriptionManager(BaseManager):
    entity = "prescriptions_prescription"

    def create(self, data):
        if not valid_prescription_number(data["prescription_number"]):
            raise ValueError(
                "Invalid prescription number. Expected RX-PUN-YYYY-NNNNNN")
        cur = self.db.execute(
            "INSERT INTO prescriptions_prescription "
            "(customer_id, prescription_number, doctor_name, issue_date, "
            "expiry_date, status, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))",
            (data["customer_id"], data["prescription_number"],
             data["doctor_name"], data["issue_date"], data["expiry_date"],
             data.get("status", "Pending"), data.get("notes", "")))
        return cur.lastrowid

    def set_status(self, rx_id, status):
        self.db.execute(
            "UPDATE prescriptions_prescription SET status = ?, "
            "updated_at = datetime('now') WHERE id = ?", (status, rx_id))


class OrderManager(BaseManager):
    entity = "orders_order"

    def create(self, customer_id, items, prescription_id=None):
        """FEFO allocation inside ONE transaction (commit/rollback by ctx)."""
        prescription = None
        if prescription_id:
            row = self.db.execute(
                "SELECT * FROM prescriptions_prescription WHERE id = ?",
                (prescription_id,)).fetchone()
            if row is None:
                raise ValueError("Prescription not found")
            prescription = dict(row)
            if prescription["customer_id"] != customer_id:
                raise ValueError(
                    "Prescription belongs to a different customer")
            if prescription["status"] != "Verified":
                raise ValueError("Prescription is not verified")
            if prescription["expiry_date"] < str(date.today()):
                raise ValueError("Prescription has expired")

        order_number = f"CLI-{date.today():%Y%m%d}-{customer_id}"
        existing = self.db.execute(
            "SELECT COUNT(*) c FROM orders_order WHERE order_number LIKE ?",
            (order_number + "%",)).fetchone()["c"]
        order_number = f"{order_number}-{existing + 1}"

        total = 0.0
        cur = self.db.execute(
            "INSERT INTO orders_order "
            "(customer_id, prescription_id, order_number, status, subtotal, "
            "total, notes, placed_at, created_at, updated_at) VALUES "
            "(?, ?, ?, 'Pending', 0, 0, '', datetime('now'), "
            "datetime('now'), datetime('now'))",
            (customer_id, prescription_id, order_number))
        order_id = cur.lastrowid

        for med_id, qty in items:
            med = self.db.execute(
                "SELECT * FROM medicines_medicine WHERE id = ?",
                (med_id,)).fetchone()
            if med is None:
                raise ValueError(f"Medicine {med_id} not found")
            med = dict(med)
            if med["prescription_required"] and not prescription_id:
                raise ValueError(
                    f"Medicine '{med['name']}' requires a valid prescription")
            remaining = qty
            batches = self.db.execute(
                "SELECT * FROM batches_batch WHERE medicine_id = ? "
                "AND quantity > 0 AND expiry_date IS NOT NULL "
                "AND expiry_date >= date('now') "
                "ORDER BY expiry_date, id", (med_id,)).fetchall()
            for batch in batches:
                if remaining <= 0:
                    break
                take = min(batch["quantity"], remaining)
                self.db.execute(
                    "UPDATE batches_batch SET quantity = quantity - ? "
                    "WHERE id = ?", (take, batch["id"]))
                line = take * float(med["unit_price"])
                total += line
                self.db.execute(
                    "INSERT INTO orders_orderitem "
                    "(order_id, medicine_id, batch_id, quantity, "
                    "unit_price, total_price) VALUES (?, ?, ?, ?, ?, ?)",
                    (order_id, med_id, batch["id"], take,
                     med["unit_price"], line))
                remaining -= take
            if remaining > 0:
                raise ValueError(
                    f"Insufficient stock for medicine {med_id}")
        self.db.execute(
            "UPDATE orders_order SET subtotal = ?, total = ? WHERE id = ?",
            (total, total, order_id))
        return order_id

    def set_status(self, order_id, status):
        self.db.execute(
            "UPDATE orders_order SET status = ?, "
            "updated_at = datetime('now') WHERE id = ?", (status, order_id))


class ETLManager:
    def run(self):
        sys.path.insert(0, str(BASE_DIR))
        import os
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django
        django.setup()
        from etl.pipeline import run_pipeline
        return run_pipeline()


class ReportManager:
    def __init__(self, db):
        self.db = db

    def compliance_report(self):
        cur = self.db.execute(
            "SELECT * FROM prescription_compliance_violations "
            "ORDER BY order_date DESC LIMIT 100")
        return [dict(r) for r in cur.fetchall()]

    def monthly_revenue(self):
        cur = self.db.execute(
            "SELECT substr(placed_at, 1, 7) AS month, COUNT(*) orders, "
            "SUM(total) revenue FROM orders_order "
            "WHERE status != 'Cancelled' GROUP BY month ORDER BY month")
        return [dict(r) for r in cur.fetchall()]


def _print_rows(rows):
    if not rows:
        print("  (no records)")
        return
    for row in rows:
        print(" ", {k: row[k] for k in list(row)[:8]})


def _input(prompt, required=True):
    value = input(prompt).strip()
    if required and not value:
        raise ValueError("A value is required.")
    return value


def main():
    print("=" * 60)
    print(" MediQuick CLI - Pharmacy Inventory & Order Management")
    print("=" * 60)
    with DatabaseManager() as db:
        medicines = MedicineManager(db)
        batches = BatchManager(db)
        customers = CustomerManager(db)
        prescriptions = PrescriptionManager(db)
        orders = OrderManager(db)
        reports = ReportManager(db)

        while True:
            print("\n--- Main Menu ---")
            print("1. Medicine Management")
            print("2. Batch Management")
            print("3. Customer Management")
            print("4. Prescription Management")
            print("5. Order Management")
            print("6. Inventory Reports")
            print("7. Prescription Compliance Report")
            print("8. ETL Pipeline")
            print("9. Exit")
            choice = _input("Select option: ")
            try:
                if choice == "1":
                    print("Medicines:")
                    _print_rows(medicines.list_all())
                    if _input("Add medicine? (y/N): ").lower() == "y":
                        new_id = medicines.create({
                            "name": _input("Name: "),
                            "category_id": int(_input("Category ID: ")),
                            "unit_price": float(_input("Unit price: ")),
                            "prescription_required":
                                _input("Prescription required? (y/N): "
                                       ).lower() == "y",
                        })
                        db.commit()
                        print(f"Created medicine {new_id}")
                elif choice == "2":
                    print("Expiring within 60 days:")
                    _print_rows(batches.expiring(60))
                    if _input("Add batch? (y/N): ").lower() == "y":
                        new_id = batches.create({
                            "medicine_id": int(_input("Medicine ID: ")),
                            "batch_number": _input("Batch number: "),
                            "expiry_date": _input("Expiry (YYYY-MM-DD): "),
                            "quantity": int(_input("Quantity: ")),
                            "selling_price": float(
                                _input("Selling price: ")),
                        })
                        db.commit()
                        print(f"Created batch {new_id}")
                elif choice == "3":
                    _print_rows(customers.list_all())
                    if _input("Add customer? (y/N): ").lower() == "y":
                        new_id = customers.create({
                            "name": _input("Name: "),
                            "email": _input("Email: "),
                            "phone": _input("Phone: ", required=False),
                            "city": "Pune",
                        })
                        db.commit()
                        print(f"Created customer {new_id}")
                    cust_id = _input("Customer ID for order history "
                                     "(blank to skip): ", required=False)
                    if cust_id:
                        _print_rows(customers.orders_for(int(cust_id)))
                elif choice == "4":
                    _print_rows(prescriptions.list_all())
                    if _input("Add prescription? (y/N): ").lower() == "y":
                        new_id = prescriptions.create({
                            "customer_id": int(_input("Customer ID: ")),
                            "prescription_number": _input(
                                "Number (RX-PUN-YYYY-NNNNNN): "),
                            "doctor_name": _input("Doctor: "),
                            "issue_date": _input("Issue date: "),
                            "expiry_date": _input("Expiry date: "),
                        })
                        db.commit()
                        print(f"Created prescription {new_id}")
                elif choice == "5":
                    _print_rows(orders.list_all(10))
                    if _input("Create order? (y/N): ").lower() == "y":
                        customer_id = int(_input("Customer ID: "))
                        med_id = int(_input("Medicine ID: "))
                        qty = int(_input("Quantity: "))
                        rx = _input("Prescription ID (blank if none): ",
                                    required=False)
                        order_id = orders.create(
                            customer_id, [(med_id, qty)],
                            int(rx) if rx else None)
                        db.commit()
                        print(f"Created order {order_id} (FEFO allocated)")
                elif choice == "6":
                    print("Monthly revenue:")
                    _print_rows(reports.monthly_revenue())
                    print("Low stock batches:")
                    cur = db.execute(
                        "SELECT * FROM batches_batch WHERE quantity <= 10 "
                        "AND quantity > 0 LIMIT 20")
                    _print_rows([dict(r) for r in cur.fetchall()])
                elif choice == "7":
                    rows = reports.compliance_report()
                    print(f"Compliance violations (showing {len(rows)}):")
                    _print_rows(rows)
                elif choice == "8":
                    result = ETLManager().run()
                    print(f"ETL result: {result}")
                elif choice == "9":
                    print("Exiting MediQuick CLI.")
                    break
                else:
                    print("Invalid option.")
            except (ValueError, sqlite3.Error) as exc:
                db.rollback()
                logger.error("CLI operation failed and was rolled back: %s",
                             exc)
                print(f"Error (rolled back): {exc}")


if __name__ == "__main__":
    main()
