"""Run SQL analysis sanity checks and produce the index query-plan report.

Usage (from backend/):  ..\\venv\\Scripts\\python.exe ..\\scripts\\run_sql_analysis.py
Writes reports/index_query_plan.txt (before/after EXPLAIN QUERY PLAN) and
prints violation / revenue summaries. Uses only parameterised-safe,
read-only queries except for the deliberate CREATE INDEX demonstration,
which is idempotent (IF NOT EXISTS).
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "db.sqlite3"
OUT = ROOT / "reports" / "index_query_plan.txt"

COMPLIANCE_QUERY = """
SELECT o.id, m.name, p.prescription_number
FROM orders_order o
JOIN orders_orderitem oi ON oi.order_id = o.id
JOIN medicines_medicine m ON m.id = oi.medicine_id
LEFT JOIN prescriptions_prescription p ON p.id = o.prescription_id
WHERE m.prescription_required = 1
  AND p.status = 'Verified'
  AND p.customer_id = o.customer_id
LIMIT 100
"""


def plan_lines(cursor, sql):
    return [row[-1] for row in cursor.execute("EXPLAIN QUERY PLAN " + sql)]


def main():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    cur.execute("DROP INDEX IF EXISTS idx_rx_compliance_status_customer")
    before = plan_lines(cur, COMPLIANCE_QUERY)

    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_rx_compliance_status_customer "
        "ON prescriptions_prescription(status, customer_id, prescription_id)"
        if False else
        "CREATE INDEX IF NOT EXISTS idx_rx_compliance_status_customer "
        "ON prescriptions_prescription(status, customer_id)")
    after = plan_lines(cur, COMPLIANCE_QUERY)

    violations = cur.execute(
        "SELECT COUNT(*) FROM prescription_compliance_violations"
    ).fetchone()[0]
    rx_sold = cur.execute(
        "SELECT COUNT(*) FROM orders_orderitem oi "
        "JOIN medicines_medicine m ON m.id = oi.medicine_id "
        "WHERE m.prescription_required = 1").fetchone()[0]
    monthly = cur.execute(
        "SELECT substr(placed_at,1,7), SUM(total) FROM orders_order "
        "WHERE status != 'Cancelled' GROUP BY 1 ORDER BY 1").fetchall()

    lines = [
        "MediQuick index query-plan comparison",
        "=====================================",
        "",
        "Query: prescription-compliance join filtered on "
        "prescriptions.status = 'Verified' AND customer_id match.",
        "",
        "EXPLAIN QUERY PLAN BEFORE index idx_rx_compliance_status_customer:",
    ]
    lines += [f"  {line}" for line in before]
    lines += [
        "",
        "EXPLAIN QUERY PLAN AFTER creating index "
        "idx_rx_compliance_status_customer "
        "ON prescriptions_prescription(status, customer_id):",
    ]
    lines += [f"  {line}" for line in after]
    lines += [
        "",
        "Interpretation:",
        "- If the AFTER plan shows 'SEARCH prescriptions_prescription "
        "USING INDEX idx_rx_compliance_status_customer' (or an equivalent "
        "index name) where the BEFORE plan scanned the table, the index "
        "helps this filtered lookup.",
        "- If both plans already used idx_rx_status_customer (created by "
        "the Django model), the new index is redundant but harmless; no "
        "performance improvement is claimed in that case.",
        "- MediQuick therefore does not claim an index speedup unless the "
        "plan text above proves it.",
        "",
        f"Prescription-only items sold: {rx_sold}",
        f"Compliance violations (SQL view): {violations}",
        "",
        "Monthly revenue (sanity check):",
    ]
    for month, revenue in monthly:
        lines.append(f"  {month}: {revenue}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
