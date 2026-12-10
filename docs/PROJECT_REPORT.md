# MediQuick — Project Report

## 1. Problem and solution

Small pharmacies in Pune typically track stock in registers or spreadsheets.
That makes three failures likely: expired medicines being dispensed,
prescription-only medicines sold without verification, and no visibility into
revenue or slow-moving stock. MediQuick is a full-stack inventory and order
management system that makes all three failures structurally difficult:

- Stock is managed per **batch** with expiry dates; order allocation uses
  **FEFO** (first-expiry-first-out) and can never pick an expired or
  unknown-expiry lot.
- **Prescription-only** medicines cannot be ordered unless a prescription
  exists that passes regex (`RX-PUN-YYYY-NNNNNN`), is verified, unexpired,
  and belongs to the ordering customer.
- All operations run inside **atomic transactions** — a failed order rolls
  back completely, so overselling and half-written orders are impossible.
- A SQL compliance view plus an equivalent Pandas analysis answer the
  business question *"which prescription-only medicines were sold without a
  valid prescription?"* and cross-check each other.

## 2. Architecture and design decisions

- **Backend:** Django 5 + DRF, one app per domain (`medicines`, `batches`,
  `customers`, `prescriptions`, `orders`, `analytics`, `etl`, `core`).
  Business rules live in a service layer (`orders/services.py`) used by both
  the REST API and tests, not buried in views.
- **Frontend:** React + Vite + Tailwind, routed SPA with a collapsible
  sidebar layout, Recharts dashboards, React Hook Form, and toast
  notifications. Every number on screen comes from a backend API; there are
  no hardcoded statistics.
- **Database:** SQLite with enforced foreign keys, UNIQUE/CHECK constraints,
  indexes, DECIMAL money, and a compliance VIEW created by migration.
  SQLite was mandated for zero-install local runs; the schema is portable.
- **CLI:** a separate menu-driven Python/sqlite3 application
  (`backend/management/cli.py`) with OOP managers, as required — it shares
  the same database file and rules but implements them with raw
  parameterised SQL.
- **ETL:** Nager.Date public-holiday API for India → Pandas transform →
  idempotent upsert into the `Holiday` table, with a documented CSV fallback.

## 3. ER diagram and normalisation

See `docs/ER_DIAGRAM.md` (Mermaid) and `docs/DATABASE_DESIGN.md`. The schema
(10 tables) is in 3NF: category/supplier/customer facts are stored once and
referenced by FK; order lines are their own table recording the dispensed
batch. The only deliberate denormalisation is the price snapshot on order
lines, required so historical invoices survive catalogue price changes.

## 4. Data cleaning

`scripts/generate_and_clean.py` creates 1,819 deliberately messy raw rows
(duplicates, whitespace/case noise, mixed date formats, missing expiries,
negative quantities). `etl/cleaning.py` normalises text, deduplicates on
(normalised name, brand, batch), parses dates with
`to_datetime(format="mixed")`, coerces numerics, and **quarantines** rows
with invalid price/quantity or unparseable expiry — missing expiries are
never invented. Outputs: `data/cleaned/cleaned_medicines.csv` (1,494 rows),
`cleaning_summary.csv`, `quarantined_records.csv`, and
`reports/data_quality_report.txt`.

## 5. ETL pipeline

Extract (requests, retry + timeout) → transform (Pandas) → load
(`update_or_create` on `(date, name, country_code)`). Running it twice loads
32 holiday rows the first time and creates **0** the second — verified live
and in pytest. When the API is unreachable the pipeline falls back to
`data/raw/holidays_fallback.csv` and logs a warning.

## 6. SQL business analysis

`backend/database/queries.sql` covers INNER/LEFT/multi joins, GROUP BY/HAVING,
CTEs, `RANK()`, running totals, expiring inventory, top sellers, monthly
revenue and the holiday comparison. The compliance view flags a
prescription-only line when the prescription is missing, malformed,
unverified, expired at order date, or belongs to another customer.

## 7. Prescription compliance findings

On the seeded data: 975 prescription-only items sold, 941 with a valid
prescription, **34 violations (96.5% compliance)** — all 34 are clearly
labelled synthetic test-scenario orders injected at seed time to prove the
detector fires. The Pandas re-implementation returns the identical count
(`reports/compliance_crosscheck.txt`). New orders cannot create violations:
the API rejects them before any stock moves (covered by tests for the
pending, expired and wrong-customer cases).

## 8. Results

- Seeded: 1,500 medicines, 3,000 batches, 550 customers, 1,100
  prescriptions, 6,500 orders.
- 41 pytest tests passing; flake8 clean; frontend production build succeeds;
  live API smoke test passes (login, all list/analytics endpoints, OTC order
  201, Rx-without-Rx 400, oversell 400 with rollback).
- Index experiment reported honestly: the compliance join's EXPLAIN plan is
  unchanged by the extra index (PK lookup already optimal), so no speedup is
  claimed (`reports/index_query_plan.txt`).

## 9. Limitations

Synthetic data only (no real patient records); SQLite write concurrency is
limited; holiday `counties` is comma-joined text rather than a child table;
the holiday-delivery comparison is observational (confounders uncontrolled);
roles are admin/pharmacist rather than fine-grained RBAC.

## 10. AI-tool disclosure

AI assistance (an LLM coding assistant, Kilo) was used to scaffold and
implement parts of this project — Django/React code, seed generation, SQL
queries, tests and documentation drafts — under human direction. All
generated code was executed, tested and verified locally (migrations,
seed, pytest, flake8, live API calls, frontend build); test and lint reports
in `reports/` are real outputs. No credentials or real personal data are
included. The student is responsible for understanding and being able to
explain every part of the submission (see `docs/VIVA_QUESTIONS.md`).
