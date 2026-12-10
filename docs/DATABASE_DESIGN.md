# MediQuick — Database Design (SQLite, normalised to 3NF)

Canonical schema: `backend/database/schema.sql` (identical table/column names
to the Django-generated tables, so raw SQL analysis and the ORM share one DB).

## Tables

| Table | Purpose |
|---|---|
| `medicines_category` | Medicine categories (Analgesic, Antibiotic, …). |
| `medicines_medicine` | Catalogue: name, generic, brand, category FK, manufacturer, Rx flag, unit price, min stock, status, SKU. |
| `batches_supplier` | Suppliers supplying stock. |
| `batches_batch` | Stock lots: batch number, mfg/expiry dates, quantity, purchase/selling price, medicine + supplier FKs. |
| `customers_customer` | Synthetic Pune customers. |
| `prescriptions_prescription` | Prescriptions with `RX-PUN-YYYY-NNNNNN` number (unique, regex-validated), doctor, dates, status. |
| `orders_order` | Orders: customer + optional prescription FK, unique order number, status pipeline, totals, timestamps. |
| `orders_orderitem` | Order lines: medicine + batch FKs (FEFO lot actually dispensed), quantity, prices. |
| `orders_orderdelivery` | 1:1 delivery record: courier, tracking, planned/actual dates. |
| `etl_holiday` | Nager.Date holidays (India) loaded by the ETL pipeline. |

## Normalisation to 3NF

- **1NF:** every column is atomic (no lists; holiday `counties` is stored as a
  comma-joined string from the API — an accepted simplification documented as
  a limitation). No repeating groups: order lines live in `orders_orderitem`.
- **2NF:** every non-key attribute depends on the whole primary key. The only
  composite unique keys are domain keys (e.g. medicine name+brand+generic);
  descriptive attributes (price, manufacturer) depend on the medicine row,
  not on part of a composite key. `OrderItem` carries its own surrogate PK.
- **3NF:** no transitive dependencies. Category names live only in
  `medicines_category`; supplier details only in `batches_supplier`; customer
  details only in `customers_customer`. Facts are stored once and referenced
  by FK. Derived values that must be historical facts (order line
  `unit_price`, order `total`) are snapshots taken at sale time — changing a
  catalogue price must not rewrite history, which is a deliberate, documented
  exception to pure "never store derivable data".

## Integrity

- `PRAGMA foreign_keys = ON` on every raw `sqlite3` connection (CLI, analysis
  scripts) and via a Django `connection_created` signal for ORM connections;
  verified by `GET /api/health/` and by pytest.
- `UNIQUE`, `NOT NULL`, `CHECK` and index definitions are in `schema.sql`
  and mirrored in Django models/migrations.
- Monetary values use `DECIMAL` (Django) — never floats.
- Dates stored as ISO `YYYY-MM-DD` text by SQLite/Django.

## Quarantined batches

`batches_batch.expiry_date` is nullable **only** so raw records whose expiry
could not be established can be kept visible-but-unsellable. FEFO allocation
excludes `NULL` expiries exactly like expired batches. This satisfies
"never silently invent missing expiry dates".

## Justification for every table

Category/Supplier prevent duplicated text (3NF) and enable
revenue-by-category / supplier reporting. Batch is separate from Medicine
because expiry and quantity are lot properties, not medicine properties.
Prescription is separate because verification is a lifecycle independent of
any single order. OrderItem is the associative entity resolving the
Order↔Medicine M:N and records the dispensed Batch. OrderDelivery models the
optional 1:1 fulfilment record used for holiday-delay analysis. Holiday is
an ETL-fed dimension table keyed by date.
