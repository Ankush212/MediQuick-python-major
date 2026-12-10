-- MediQuick SQL analysis queries (SQLite)
-- Run with: sqlite3 backend/db.sqlite3 < backend/database/queries.sql
-- (or via scripts/run_sql_analysis.py which also writes the index plan report)

-- 1. INNER JOIN: orders with their items and medicines
SELECT o.order_number, c.name AS customer, m.name AS medicine,
       oi.quantity, oi.unit_price, oi.total_price
FROM orders_order o
INNER JOIN orders_orderitem oi ON oi.order_id = o.id
INNER JOIN medicines_medicine m ON m.id = oi.medicine_id
INNER JOIN customers_customer c ON c.id = o.customer_id
ORDER BY o.placed_at DESC
LIMIT 20;

-- 2. LEFT JOIN: medicines with no batches yet
SELECT m.name, m.category_id
FROM medicines_medicine m
LEFT JOIN batches_batch b ON b.medicine_id = m.id
WHERE b.id IS NULL
LIMIT 20;

-- 3. Multi-table JOIN: revenue by category
SELECT cat.name AS category, COUNT(DISTINCT o.id) AS orders,
       SUM(oi.total_price) AS revenue
FROM orders_order o
JOIN orders_orderitem oi ON oi.order_id = o.id
JOIN medicines_medicine m ON m.id = oi.medicine_id
JOIN medicines_category cat ON cat.id = m.category_id
WHERE o.status != 'Cancelled'
GROUP BY cat.name
ORDER BY revenue DESC;

-- 4/6. GROUP BY + aggregates with HAVING: busy months
SELECT substr(placed_at, 1, 7) AS month, COUNT(*) AS orders,
       SUM(total) AS revenue, AVG(total) AS avg_order_value
FROM orders_order
WHERE status != 'Cancelled'
GROUP BY month
HAVING COUNT(*) >= 100
ORDER BY month;

-- 7. CTE: monthly revenue with previous-month comparison
WITH monthly AS (
    SELECT substr(placed_at, 1, 7) AS month, SUM(total) AS revenue
    FROM orders_order
    WHERE status != 'Cancelled'
    GROUP BY month
)
SELECT month, revenue,
       LAG(revenue) OVER (ORDER BY month) AS prev_month_revenue,
       revenue - COALESCE(LAG(revenue) OVER (ORDER BY month), 0) AS delta
FROM monthly
ORDER BY month;

-- 8. Window function RANK(): top medicines per category
SELECT medicine_name, category_name, total_qty,
       RANK() OVER (PARTITION BY category_name ORDER BY total_qty DESC) AS rnk
FROM (
    SELECT m.name AS medicine_name, cat.name AS category_name,
           SUM(oi.quantity) AS total_qty
    FROM orders_orderitem oi
    JOIN medicines_medicine m ON m.id = oi.medicine_id
    JOIN medicines_category cat ON cat.id = m.category_id
    GROUP BY m.name, cat.name
) ranked
WHERE rnk <= 3
ORDER BY category_name, rnk;

-- 9. Running total of monthly revenue
WITH monthly AS (
    SELECT substr(placed_at, 1, 7) AS month, SUM(total) AS revenue
    FROM orders_order
    WHERE status != 'Cancelled'
    GROUP BY month
)
SELECT month, revenue,
       SUM(revenue) OVER (ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING
                         AND CURRENT ROW) AS running_total
FROM monthly
ORDER BY month;

-- 10. Prescription compliance (business question view)
SELECT * FROM prescription_compliance_violations
ORDER BY order_date DESC;

-- Compliance summary counts
SELECT
    (SELECT COUNT(*) FROM orders_orderitem oi
     JOIN medicines_medicine m ON m.id = oi.medicine_id
     WHERE m.prescription_required = 1) AS rx_only_sold_items,
    (SELECT COUNT(*) FROM prescription_compliance_violations) AS violations;

-- 11. Expiring inventory (next 60 days) and expired batches
SELECT b.batch_number, m.name AS medicine, b.expiry_date, b.quantity
FROM batches_batch b
JOIN medicines_medicine m ON m.id = b.medicine_id
WHERE b.expiry_date IS NOT NULL
  AND b.expiry_date BETWEEN date('now') AND date('now', '+60 days')
ORDER BY b.expiry_date;

SELECT COUNT(*) AS expired_batches
FROM batches_batch
WHERE expiry_date IS NOT NULL AND expiry_date < date('now');

-- 12. Top-selling medicines
SELECT m.name, SUM(oi.quantity) AS units_sold,
       SUM(oi.total_price) AS revenue
FROM orders_orderitem oi
JOIN medicines_medicine m ON m.id = oi.medicine_id
JOIN orders_order o ON o.id = oi.order_id
WHERE o.status != 'Cancelled'
GROUP BY m.name
ORDER BY units_sold DESC
LIMIT 15;

-- 13. Monthly revenue
SELECT substr(placed_at, 1, 7) AS month, COUNT(*) AS orders,
       SUM(total) AS revenue
FROM orders_order
WHERE status != 'Cancelled'
GROUP BY month
ORDER BY month;

-- 14. Holiday delivery comparison (observational, not causal)
SELECT
    CASE WHEN EXISTS (SELECT 1 FROM etl_holiday h
                      WHERE h.date = date(o.placed_at))
         THEN 'Ordered on a public holiday'
         ELSE 'Ordinary day'
    END AS order_day_type,
    COUNT(*) AS delivered_orders,
    AVG(julianday(d.actual_delivery_date) - julianday(date(o.placed_at)))
        AS avg_delivery_days
FROM orders_order o
JOIN orders_orderdelivery d ON d.order_id = o.id
WHERE o.status = 'Delivered' AND d.actual_delivery_date IS NOT NULL
GROUP BY order_day_type;
