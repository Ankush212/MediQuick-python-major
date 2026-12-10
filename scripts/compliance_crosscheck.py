"""Cross-check SQL compliance view against a Pandas implementation.

Reads the same SQLite tables with pandas.read_sql_query (parameterised
where values are bound), recomputes violations in Pandas, and asserts the
row counts match the SQL view. Writes reports/compliance_crosscheck.txt.
"""
import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "db.sqlite3"
OUT = ROOT / "reports" / "compliance_crosscheck.txt"
RX_RE = re.compile(r"^RX-PUN-\d{4}-\d{6}$")


def pandas_violations(conn):
    orders = pd.read_sql_query("SELECT * FROM orders_order", conn)
    items = pd.read_sql_query("SELECT * FROM orders_orderitem", conn)
    meds = pd.read_sql_query("SELECT * FROM medicines_medicine", conn)
    rxs = pd.read_sql_query("SELECT * FROM prescriptions_prescription", conn)
    merged = items.merge(meds, left_on="medicine_id", right_on="id",
                         suffixes=("", "_med"))
    merged = merged[merged["prescription_required"] == 1]
    merged = merged.merge(
        orders[["id", "customer_id", "prescription_id", "placed_at",
                "status"]].rename(
            columns={"id": "order_id", "status": "order_status"}),
        on="order_id")
    merged = merged[merged["order_status"] != "Cancelled"]
    merged = merged.merge(
        rxs[["id", "prescription_number", "status", "customer_id",
             "expiry_date"]].rename(
            columns={"id": "rx_id", "status": "rx_status",
                     "customer_id": "rx_customer_id",
                     "expiry_date": "rx_expiry_date"}),
        left_on="prescription_id", right_on="rx_id", how="left")

    def reason(row):
        if pd.isna(row["rx_id"]):
            return "No prescription record linked to order"
        if not RX_RE.match(str(row["prescription_number"])):
            return "Invalid prescription number format"
        if row["rx_customer_id"] != row["customer_id"]:
            return "Prescription belongs to a different customer"
        if row["rx_status"] != "Verified":
            return "Prescription not verified"
        if str(row["rx_expiry_date"]) < str(row["placed_at"])[:10]:
            return "Prescription expired before order date"
        return None

    merged["violation_reason"] = merged.apply(reason, axis=1)
    return merged[merged["violation_reason"].notna()]


def main():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")
    sql_count = conn.execute(
        "SELECT COUNT(*) FROM prescription_compliance_violations"
    ).fetchone()[0]
    pandas_violations_df = pandas_violations(conn)
    rx_total = conn.execute(
        "SELECT COUNT(*) FROM orders_orderitem oi "
        "JOIN medicines_medicine m ON m.id = oi.medicine_id "
        "WHERE m.prescription_required = 1").fetchone()[0]

    lines = [
        "Prescription compliance cross-check (SQL view vs Pandas)",
        "=========================================================",
        f"Prescription-only items sold: {rx_total}",
        f"SQL view violations: {sql_count}",
        f"Pandas violations: {len(pandas_violations_df)}",
        f"Match: {sql_count == len(pandas_violations_df)}",
        "",
        "Violations by reason (Pandas):",
    ]
    if len(pandas_violations_df):
        for reason, count in pandas_violations_df[
                "violation_reason"].value_counts().items():
            lines.append(f"  {reason}: {count}")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    assert sql_count == len(pandas_violations_df), "SQL/Pandas mismatch"


if __name__ == "__main__":
    main()
