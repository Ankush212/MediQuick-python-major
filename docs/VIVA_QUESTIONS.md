# MediQuick — Viva Questions & Answers

## Architecture & stack

1. **Why Django + DRF for the backend and React for the frontend?**
   Django gives auth, ORM, migrations and admin out of the box; DRF adds
   serialisers, viewsets and token auth. React/Vite gives a component SPA
   that consumes only the REST API, so the two tiers are independently runnable.

2. **How is the frontend authenticated?**
   `POST /api/auth/login/` verifies credentials with Django's password
   hashing and returns a DRF authtoken. The SPA stores the token and sends
   `Authorization: Token …`. Every API except login/health requires
   `IsAuthenticated`; the SPA redirects to `/login` on 401.

3. **Why SQLite instead of PostgreSQL/MySQL?**
   The brief mandates SQLite for zero-dependency local runs on student
   laptops. The schema is still fully relational (FKs, CHECKs, indexes, a
   VIEW), and the ORM keeps a port of the schema simple if a server DB is
   adopted later.

## Database

4. **How is SQLite foreign-key enforcement enabled?**
   `PRAGMA foreign_keys = ON` — executed by a Django `connection_created`
   signal for ORM connections and on every raw `sqlite3.connect()` in the
   CLI/analysis scripts. `GET /api/health/` and a pytest test verify it.

5. **Explain 1NF, 2NF, 3NF in this schema.**
   1NF: atomic columns, order lines in their own table. 2NF: non-key fields
   depend on the whole PK. 3NF: no transitive dependencies — category and
   supplier names exist in exactly one table and are referenced by FK.

6. **Why is Batch a separate table from Medicine?**
   Expiry, quantity and price vary per lot; a medicine has many batches.
   FEFO allocation needs lot-level expiry ordering.

7. **Why store `unit_price` on OrderItem if Medicine has a price?**
   Historical snapshot: if the catalogue price changes tomorrow, yesterday's
   invoice must not change. This is a deliberate, documented exception.

8. **What constraints protect data quality?**
   UNIQUE (batch number, prescription number, email, order number…), CHECK
   (positive prices, non-negative stock, status enums), NOT NULL, FKs with
   RESTRICT/SET NULL/CASCADE chosen per relationship.

9. **Why decimal for money?**
   Binary floats cannot represent decimal currency exactly; DECIMAL in
   SQLite (stored as numeric text) / Django `DecimalField` avoids rounding
   drift in totals.

10. **What does the compliance VIEW do?**
    It LEFT JOINs orders to prescriptions and returns every prescription-only
    line whose prescription is missing, malformed, unverified, expired at
    order date, or owned by another customer — with a reason per row.

## Business logic

11. **What is FEFO and where is it implemented?**
    First-Expiry-First-Out: order allocation orders eligible batches by
    `expiry_date` ascending (`orders/services.py`, CLI `OrderManager`).
    Expired and NULL-expiry (quarantined) batches are excluded.

12. **How is overselling prevented?**
    Allocation sums only unexpired available batches; if available <
    requested the whole atomic transaction raises and rolls back — no partial
    deduction, no orphan order.

13. **How are transactions guaranteed?**
    `create_order` is wrapped in `django.db.transaction.atomic`; the CLI uses
    a context manager that commits on success and rolls back on exception.
    Pytest proves rollback leaves stock untouched.

14. **Prescription validation rules?**
    Number matches `^RX-PUN-\d{4}-\d{6}$` (Python `re`), unique in DB, linked
    prescription exists, status `Verified`, not expired, and
    `prescription.customer == order.customer`. Enforced before dispatch.

15. **Why check expiry against the order date, not today, in the VIEW?**
    Historical correctness: a prescription valid when the order was placed
    but expired since then was not a violation at sale time.

## Data pipeline

16. **How was synthetic data generated?**
    `manage.py seed_database` uses Faker-style composition with a fixed RNG
    seed (deterministic, re-runnable): 1,500 medicines, 3,000 batches, 550
    customers, 1,100 prescriptions, 6,500 orders for Pune.

17. **How is seeding idempotent?**
    Guards (`if count >= target: return`) plus UNIQUE constraints and
    `ignore_conflicts`; running it twice changes nothing.

18. **What does the Pandas cleaning pipeline do?**
    Generates 1,800+ messy raw rows, then: normalises text (strip/title),
    `drop_duplicates` on (name, brand, batch), `to_datetime(format='mixed')`,
    coerces numerics, quarantines invalid/missing-expiry rows, and engineers
    days-to-expiry, expiry/stock status, revenue and order month/year.

19. **Why quarantine instead of deleting or guessing missing expiries?**
    Inventing an expiry could make unsafe stock sellable. Quarantined rows
    stay visible for audit but are excluded from cleaned/sellable data.

20. **How does the duplicate strategy work?**
    Same normalised (name, brand, batch) = duplicate lot record → keep first.
    Same medicine with a different batch is a legitimate different lot.

21. **How does the ETL work?**
    `etl/extract.py` calls Nager.Date (India) with retries/timeout;
    `transform.py` builds a tidy DataFrame; `load.py` upserts via
    `update_or_create` on the holiday UNIQUE constraint, so re-runs create
    zero duplicates (proven by running it twice in tests).

22. **What if the API is down?**
    Documented fallback: `data/raw/holidays_fallback.csv` (same columns),
    used automatically on request failure or with `--fallback`.

23. **How is the holiday-delivery analysis interpreted?**
    Observational comparison of average delivery days (on-holiday vs near vs
    ordinary). Confounders exist, so no causal claim is made.

## SQL & analytics

24. **Show a CTE and a window function from the project.**
    CTE: monthly revenue with `LAG()` for month-on-month delta. Window:
    `RANK() OVER (PARTITION BY category ORDER BY units DESC)` for top-3 per
    category; running total uses `SUM() OVER (... ROWS UNBOUNDED PRECEDING)`.

25. **Did the compliance index help?**
    The recorded EXPLAIN QUERY PLAN shows the planner already used the PK for
    the id-join, so the plan is unchanged; the report says so honestly rather
    than claiming a speedup. The (status, customer) index serves
    status-filtered compliance scans.

26. **SQL vs Pandas compliance — do they agree?**
    Yes: both return 34 violations on seeded data (975 Rx items sold).
    `scripts/compliance_crosscheck.py` asserts equality and writes the report.

27. **Why are there 34 violations at all if the API blocks them?**
    They are labelled `[SYNTHETIC TEST SCENARIO]` historical orders injected
    at seed time purely to prove detection works. A detector that can never
    fire proves nothing.

## Quality & security

28. **What is tested?**
    41 pytest tests: FK enforcement, CRUD APIs, regex accept/reject, duplicate
    prescription rejection, expired-batch exclusion, FEFO stock reduction,
    rollback, pending/expired/wrong-customer prescription rejection, ETL
    idempotency, Pandas cleaning, auth (login/logout/token), compliance view.

29. **How are passwords/secrets handled?**
    Django password hashing; secret key and admin password come from `.env`
    (git-ignored, with `.env.example` placeholders). CORS is restricted to the
    local Vite origin. Raw SQL is parameterised.

30. **Why token auth rather than session-only for the SPA?**
    The SPA is a separate origin; DRF tokens are simple, stateless for the
    API, and easily invalidated on logout (token row deleted). Session auth
    is also enabled for the Django admin.

31. **What are the limitations?**
    Synthetic data (no real patients); SQLite concurrency limits; holiday
    `counties` stored comma-joined; holiday analysis is observational;
    single-admin role model (no per-pharmacist RBAC granularity beyond
    authenticated staff).

32. **How would you scale this?**
    Swap SQLite for PostgreSQL (schema already relational), add pagination
    everywhere (done), move ETL to a scheduled job, add Redis cache for
    analytics, and split read replicas — the API layer already isolates the
    frontend from storage choices.
