from django.db import migrations

VIEW_SQL = """
CREATE VIEW IF NOT EXISTS prescription_compliance_violations AS
SELECT
    o.id AS order_id,
    o.placed_at AS order_date,
    c.name AS customer_name,
    m.name AS medicine_name,
    p.prescription_number AS prescription_number,
    p.status AS prescription_status,
    CASE
        WHEN p.id IS NULL
            THEN 'No prescription record linked to order'
        WHEN p.prescription_number NOT GLOB
             'RX-PUN-[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9]'
            THEN 'Invalid prescription number format'
        WHEN p.customer_id != o.customer_id
            THEN 'Prescription belongs to a different customer'
        WHEN p.status != 'Verified'
            THEN 'Prescription not verified (status=' || p.status || ')'
        WHEN p.expiry_date < date(o.placed_at)
            THEN 'Prescription expired before order date'
        ELSE 'Unknown violation'
    END AS violation_reason
FROM orders_order o
JOIN orders_orderitem oi ON oi.order_id = o.id
JOIN medicines_medicine m ON m.id = oi.medicine_id
JOIN customers_customer c ON c.id = o.customer_id
LEFT JOIN prescriptions_prescription p ON p.id = o.prescription_id
WHERE m.prescription_required = 1
  AND o.status != 'Cancelled'
  AND (
        p.id IS NULL
        OR p.prescription_number NOT GLOB
           'RX-PUN-[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9]'
        OR p.customer_id != o.customer_id
        OR p.status != 'Verified'
        OR p.expiry_date < date(o.placed_at)
      );
"""


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql=VIEW_SQL,
            reverse_sql="DROP VIEW IF EXISTS prescription_compliance_violations;",
        ),
    ]
