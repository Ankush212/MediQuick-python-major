-- MediQuick relational schema (SQLite, 3NF)
-- Django creates these tables via migrations; this file is the canonical
-- reference schema for the case-study report. Table names match Django's
-- generated names so the two are interchangeable for analysis scripts.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS medicines_category (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS medicines_medicine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(200) NOT NULL,
    generic_name VARCHAR(200) NOT NULL DEFAULT '',
    brand VARCHAR(150) NOT NULL DEFAULT '',
    category_id INTEGER NOT NULL REFERENCES medicines_category(id) ON DELETE RESTRICT,
    description TEXT NOT NULL DEFAULT '',
    manufacturer VARCHAR(200) NOT NULL DEFAULT '',
    prescription_required BOOLEAN NOT NULL DEFAULT 0,
    unit_price DECIMAL NOT NULL CHECK (unit_price > 0),
    min_stock_level INTEGER NOT NULL DEFAULT 10 CHECK (min_stock_level >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'Active'
        CHECK (status IN ('Active','Inactive','Discontinued')),
    sku VARCHAR(50) NOT NULL DEFAULT '' UNIQUE,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    CONSTRAINT uniq_medicine_name_brand_generic
        UNIQUE (name, brand, generic_name)
);
CREATE INDEX IF NOT EXISTS idx_med_cat_status
    ON medicines_medicine(category_id, status);
CREATE INDEX IF NOT EXISTS idx_med_rxreq
    ON medicines_medicine(prescription_required);

CREATE TABLE IF NOT EXISTS batches_supplier (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(200) NOT NULL UNIQUE,
    email VARCHAR(254) NOT NULL DEFAULT '',
    phone VARCHAR(20) NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    city VARCHAR(100) NOT NULL DEFAULT 'Pune',
    created_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS batches_batch (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id INTEGER NOT NULL REFERENCES medicines_medicine(id) ON DELETE CASCADE,
    supplier_id INTEGER REFERENCES batches_supplier(id) ON DELETE SET NULL,
    batch_number VARCHAR(60) NOT NULL UNIQUE,
    manufacturing_date DATE,
    expiry_date DATE,  -- NULL only for quarantined raw records (never sellable)
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    purchase_price DECIMAL NOT NULL DEFAULT 0 CHECK (purchase_price >= 0),
    selling_price DECIMAL NOT NULL CHECK (selling_price > 0),
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_batch_expiry ON batches_batch(expiry_date);
CREATE INDEX IF NOT EXISTS idx_batch_med_expiry
    ON batches_batch(medicine_id, expiry_date);

CREATE TABLE IF NOT EXISTS customers_customer (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(200) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    city VARCHAR(100) NOT NULL DEFAULT 'Pune',
    postal_code VARCHAR(10) NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_customer_city ON customers_customer(city);

CREATE TABLE IF NOT EXISTS prescriptions_prescription (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers_customer(id) ON DELETE CASCADE,
    prescription_number VARCHAR(30) NOT NULL UNIQUE,
    doctor_name VARCHAR(200) NOT NULL,
    issue_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending','Verified','Rejected')),
    notes TEXT NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    CHECK (expiry_date >= issue_date)
);
CREATE INDEX IF NOT EXISTS idx_rx_status_customer
    ON prescriptions_prescription(status, customer_id);
CREATE INDEX IF NOT EXISTS idx_rx_expiry
    ON prescriptions_prescription(expiry_date);

CREATE TABLE IF NOT EXISTS orders_order (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers_customer(id) ON DELETE RESTRICT,
    prescription_id INTEGER REFERENCES prescriptions_prescription(id) ON DELETE SET NULL,
    order_number VARCHAR(30) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending','Confirmed','Processing','Packed','Shipped','Delivered','Cancelled')),
    subtotal DECIMAL NOT NULL DEFAULT 0,
    total DECIMAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    placed_at DATETIME NOT NULL,
    delivered_at DATETIME,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_order_status_date
    ON orders_order(status, placed_at);
CREATE INDEX IF NOT EXISTS idx_order_customer_date
    ON orders_order(customer_id, placed_at);

CREATE TABLE IF NOT EXISTS orders_orderitem (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders_order(id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines_medicine(id) ON DELETE RESTRICT,
    batch_id INTEGER REFERENCES batches_batch(id) ON DELETE SET NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 1),
    unit_price DECIMAL NOT NULL,
    total_price DECIMAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_item_medicine ON orders_orderitem(medicine_id);
CREATE INDEX IF NOT EXISTS idx_item_batch ON orders_orderitem(batch_id);

CREATE TABLE IF NOT EXISTS orders_orderdelivery (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders_order(id) ON DELETE CASCADE,
    courier VARCHAR(150) NOT NULL DEFAULT '',
    tracking_number VARCHAR(80) NOT NULL DEFAULT '',
    planned_delivery_date DATE,
    actual_delivery_date DATE,
    status VARCHAR(20) NOT NULL DEFAULT 'In transit'
);

CREATE TABLE IF NOT EXISTS etl_holiday (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    local_name VARCHAR(200) NOT NULL,
    name VARCHAR(200) NOT NULL,
    country_code VARCHAR(2) NOT NULL DEFAULT 'IN',
    global_flag BOOLEAN NOT NULL DEFAULT 1,
    counties VARCHAR(500) NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    CONSTRAINT uniq_holiday_date_name_country
        UNIQUE (date, name, country_code)
);
CREATE INDEX IF NOT EXISTS idx_holiday_date ON etl_holiday(date);

-- Business-question view (also created by Django migration
-- orders/migrations/0002_compliance_view.py)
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
