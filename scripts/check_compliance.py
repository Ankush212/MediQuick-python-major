import sqlite3

c = sqlite3.connect("db.sqlite3")
c.execute("PRAGMA foreign_keys=ON")
print("fk", c.execute("PRAGMA foreign_keys").fetchone())
print("violations",
      c.execute("SELECT COUNT(*) FROM "
                "prescription_compliance_violations").fetchone())
for r in c.execute(
        "SELECT violation_reason, COUNT(*) "
        "FROM prescription_compliance_violations GROUP BY 1"):
    print(r)
print("rx sold", c.execute(
    "SELECT COUNT(*) FROM orders_orderitem oi "
    "JOIN medicines_medicine m ON m.id=oi.medicine_id "
    "WHERE m.prescription_required=1").fetchone())
for r in c.execute("SELECT * FROM prescription_compliance_violations "
                   "LIMIT 3"):
    print(r)
