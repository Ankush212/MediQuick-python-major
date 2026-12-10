# MediQuick — ER Diagram

```mermaid
erDiagram
    CATEGORY ||--o{ MEDICINE : "1:M, a category classifies many medicines"
    MEDICINE ||--o{ BATCH : "1:M, a medicine has many stock lots"
    SUPPLIER ||--o{ BATCH : "1:M, a supplier supplies many batches"
    CUSTOMER ||--o{ PRESCRIPTION : "1:M, a customer holds many prescriptions"
    CUSTOMER ||--o{ ORDER : "1:M, a customer places many orders"
    PRESCRIPTION ||--o{ ORDER : "1:M, one prescription may support many orders"
    ORDER ||--|{ ORDERITEM : "1:M, an order contains at least one item"
    MEDICINE ||--o{ ORDERITEM : "1:M, a medicine appears on many order lines"
    BATCH ||--o{ ORDERITEM : "1:M, a batch may be dispensed on many lines"
    ORDER ||--o| ORDERDELIVERY : "1:0..1, delivery record where applicable"
    HOLIDAY {
        int id PK
        date date UK
        varchar name UK
        varchar country_code UK
        varchar local_name
        boolean global_flag
        varchar counties
    }
```

## Cardinalities and justification

| Relationship | Cardinality | Justification |
|---|---|---|
| Category → Medicine | 1:M | Category name stored once; medicines reference it (3NF). |
| Medicine → Batch | 1:M | Same medicine arrives in many lots with different expiry dates. |
| Supplier → Batch | 1:M | Lots are bought from suppliers; supplier details stored once. |
| Customer → Prescription | 1:M | A customer may present several prescriptions over time. |
| Customer → Order | 1:M | Repeat ordering is normal for a pharmacy. |
| Prescription → Order | 1:M | One verified prescription may be reused for refills while valid. |
| Order → OrderItem | 1:M | An order has multiple medicine lines; totals are derived from lines. |
| Medicine → OrderItem | 1:M | Sales history per medicine. |
| Batch → OrderItem | 1:M | FEFO records exactly which lot was dispensed per line. |
| Order → OrderDelivery | 1:0..1 | Delivery/tracking exists only once an order is dispatched. |
| Holiday | standalone | Lookup table by date for delivery-delay analysis; no FK required. |

## Keys and constraints

- **Primary keys:** surrogate `id` on every table.
- **Unique:** `Category.name`, `Medicine.sku`, `(Medicine.name, brand, generic_name)`,
  `Supplier.name`, `Batch.batch_number`, `Customer.email`,
  `Prescription.prescription_number`, `Order.order_number`,
  `OrderDelivery.order_id`, `(Holiday.date, name, country_code)`.
- **CHECK:** positive prices, non-negative quantities/min-stock,
  status enumerations, prescription `expiry_date >= issue_date`.
- **Indexes:** medicine category/status and prescription-required flag,
  batch expiry and (medicine, expiry), prescription (status, customer)
  and expiry, order (status, placed_at) and (customer, placed_at),
  order-item medicine/batch, holiday date.
