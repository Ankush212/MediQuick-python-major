# MediQuick — Online Pharmacy Inventory and Order Management System

A complete full-stack academic project (Case Study No. 8): React dashboard +
Django REST API + SQLite (3NF, enforced FKs) + Pandas cleaning + Nager.Date
ETL + SQL analytics + a menu-driven Python CLI. All data is **synthetic**
(Pune), there are no real patient records, and no credential is committed.

---

## 1. Introduction

MediQuick manages a pharmacy's medicine catalogue, stock batches (with
expiry/FEFO rules), customers, prescriptions and orders, and answers the
business question: **"Which prescription-only medicines were sold without a
valid prescription record?"** — via a SQL view cross-checked with Pandas.

## 2. Problem statement

Spreadsheet/register-based pharmacy stock-keeping leads to expired stock
being dispensed, unverified prescription-only sales, overselling, and no
revenue/expiry visibility.

## 3. Objectives

- CRUD + search/filter/pagination for medicines, batches, customers,
  prescriptions and orders, all backed by real APIs.
- Transactional, FEFO-based order creation with prescription validation.
- Normalised 3NF SQLite schema with a compliance SQL view.
- Pandas cleaning of ≥1,000 messy raw records with quarantine (never invent
  missing expiry dates).
- Idempotent Nager.Date holiday ETL + observational holiday-delivery analysis.
- OOP sqlite3 CLI, pytest suite, flake8 reports, PDF report, viva pack.

## 4. Technology stack

| Layer | Tech |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide, React Hot Toast, React Hook Form |
| Backend | Python 3.12+, Django 5, DRF, django-cors-headers, token + session auth |
| Database | SQLite (Django ORM + `schema.sql`, PRAGMA foreign_keys=ON) |
| Data | Pandas, NumPy, Faker, Requests, python-dotenv |
| Quality | pytest + pytest-django (41 tests), flake8, logging |
| Report | ReportLab PDF |
| VCS | Git (no push performed — see §18) |

## 5. Project architecture

```
MediQuick/
├── backend/   Django project (config, core, medicines, batches, customers,
│              prescriptions, orders, analytics, etl apps; management/cli.py;
│              tests/; database/schema.sql + queries.sql; logs/; reports)
├── frontend/  Vite React SPA (src/pages, layouts, services, context, utils)
├── data/      raw/ (messy CSV + holiday fallback), cleaned/, generated/
├── docs/      ER_DIAGRAM.md, DATABASE_DESIGN.md, SQL_ANALYSIS.md,
│              PROJECT_REPORT.md, VIVA_QUESTIONS.md
├── scripts/   generate_and_clean.py, run_sql_analysis.py,
│              compliance_crosscheck.py, api_smoke_test.py
├── reports/   pytest/flake8/data-quality/index-plan/compliance/PDF outputs
└── README.md
```

## 6. Database design

10 tables (Category, Medicine, Supplier, Batch, Customer, Prescription,
Order, OrderItem, OrderDelivery, Holiday), FKs/UNIQUE/CHECK/indexes, DECIMAL
money, ISO dates. Full canonical schema: `backend/database/schema.sql`;
design rationale and 3NF argument: `docs/DATABASE_DESIGN.md`.

## 7. ER diagram

See `docs/ER_DIAGRAM.md` (Mermaid `erDiagram` with cardinalities).

## 8. 3NF explanation

1NF atomic values + separate line-item table; 2NF whole-key dependency;
3NF facts stored once (category/supplier/customer referenced by FK).
Documented exception: order-line price snapshot for invoice history.

## 9. Features

- **Auth:** login/logout/profile (DRF token), protected SPA routes,
  401 → `/login`, credentials from env only.
- **Dashboard:** live totals, monthly revenue, pending/low-stock/expiring/
  expired counts, prescription stats, 5 charts, recent activity lists.
- **Medicines:** CRUD, search, category/Rx/stock filters, pagination, detail view.
- **Batches:** CRUD with expired / ≤30d / ≤60d / low-stock alerts; expired
  batches can never be allocated.
- **Customers:** CRUD, search, order-history deep view.
- **Prescriptions:** `RX-PUN-YYYY-NNNNNN` regex (Python `re`) + uniqueness,
  verify/reject actions, expiry display.
- **Orders:** atomic creation (validate customer → stock → batch expiry →
  prescription → FEFO allocation → totals), status pipeline incl. cancel with
  stock restore, date/customer/status filters, order detail with batches used.
- **Analytics:** daily/monthly sales, revenue by category, top sellers,
  stock valuation, expiry buckets, holiday comparison (observational), CSV
  export, and the compliance panel with violation table + CSV export.

## 10. API documentation

Base URL `http://127.0.0.1:8000/api`. All endpoints require
`Authorization: Token <token>` except login and health.

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/login/` `/auth/logout/` | Token issue/revoke |
| GET | `/auth/profile/` `/health/` | Current user / FK-enforcement check |
| GET/POST/PUT/DELETE | `/medicines/`, `/categories/` | Catalogue CRUD (filters: `search, category, prescription_required, status, stock_status`) |
| GET/POST/PUT/DELETE | `/batches/`, `/suppliers/` | Lots CRUD (filter: `alert=expired|expiring30|expiring60|low_stock`) |
| GET/POST/PUT/DELETE | `/customers/` | Customers CRUD |
| GET/POST/PUT/DELETE | `/prescriptions/` | Rx CRUD; `POST /{id}/verify/`, `POST /{id}/reject/` |
| GET/POST | `/orders/` | List (filters: `status, customer, date_from, date_to`) / create |
| PATCH | `/orders/{id}/status/` | Status change; `Cancelled` restores stock |
| GET | `/analytics/dashboard|sales|inventory|expiry|compliance|holidays/` | Analytics (`sales`: `date_from/date_to`; `holidays`: `window_days`) |

Pagination: `?page=&page_size=` (default 20, max 200), DRF `{count, results}`.

## 11. Data generation instructions

```powershell
cd backend
..\venv\Scripts\python.exe manage.py seed_database            # seed=42 default
..\venv\Scripts\python.exe manage.py seed_database --seed 7   # different data
```
Idempotent: re-running creates no duplicates (1,500 medicines, 3,000
batches, 550 customers, 1,100 prescriptions, 6,500 orders on a fresh DB).
The seed also creates the admin user from env vars (§14) and 34 labelled
`[SYNTHETIC TEST SCENARIO]` historical orders so compliance detection is
provable.

Pandas cleaning demo (1,819 messy rows → cleaned + quarantined):
```powershell
..\venv\Scripts\python.exe ..\scripts\generate_and_clean.py
```

## 12. ETL instructions

```powershell
cd backend
..\venv\Scripts\python.exe manage.py run_etl            # live Nager.Date API (IN)
..\venv\Scripts\python.exe manage.py run_etl --fallback # documented CSV fallback
```
Running twice is safe (0 duplicates — UNIQUE upsert). Years are configured
via `NAGER_HOLIDAY_YEARS` in `.env`. Note: in the development sandbox the
live API returned non-JSON, so the fallback path was exercised end-to-end;
on a normal connection the API path is used automatically.

## 13. CLI instructions

```powershell
cd backend
..\venv\Scripts\python.exe management\cli.py
```
Menu: medicines, batches, customers, prescriptions, orders, inventory
reports, compliance report, ETL, exit. Raw sqlite3, parameterised SQL,
commit/rollback context manager, regex prescription validation.

## 14. Backend setup — Windows 11 (PowerShell, tested)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env        # then edit secrets/admin password
python manage.py migrate
python manage.py seed_database
python manage.py runserver
```
Open `http://127.0.0.1:8000/api/health/` for a sanity check. Login with the
`MEDIQUICK_ADMIN_USER` / `MEDIQUICK_ADMIN_PASSWORD` values from your `.env`
(defaults in `.env.example`: `admin` / `admin123` — **change them**).

## 15. Frontend setup — Windows 11 (PowerShell, tested)

```powershell
cd frontend
npm install
npm run dev
```
Open the Vite URL printed (`http://127.0.0.1:5173`). Optional:
`Copy-Item .env.example .env` to override `VITE_API_BASE_URL`.

## 16. macOS setup (Terminal/zsh)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # edit secrets
python manage.py migrate
python manage.py seed_database
python manage.py runserver

# second terminal:
cd frontend
npm install
npm run dev
```
CLI: `python management/cli.py`. Tests/lint commands are identical
(`python -m pytest`, `python -m flake8 .`).

## 17. Testing & quality instructions

```powershell
cd backend
python -m pytest -q
python -m flake8 .
```
Outputs are saved to `reports/pytest_report.txt` and
`reports/flake8_report.txt` (regenerate with
`python -m pytest -q 2>&1 | Tee-Object ..\reports\pytest_report.txt`).
SQL analysis + cross-check:
`python ..\scripts\run_sql_analysis.py` and
`python ..\scripts\compliance_crosscheck.py`.

## 18. Git instructions

```powershell
git init
git add .
git commit -m "MediQuick: complete full-stack pharmacy system"
```
`.gitignore` excludes venvs, `node_modules`, `.env`, `__pycache__`, logs and
the local SQLite DB while keeping `.env.example`. **Nothing has been pushed
to GitHub** — push only when ready:
`git remote add origin <your-repo-url>; git push -u origin main`
(never commit a real `.env`).

## 19. Screenshots

Run the app (§14–15) and capture: Login, Dashboard, Medicines (filters),
Orders (create-order modal), Analytics (compliance panel). The PDF report in
`reports/MediQuick_Project_Report.pdf` summarises design and findings; this
README intentionally contains no fabricated screenshot images.

## 20. Known limitations

- Synthetic data only — not suitable for real dispensing decisions.
- SQLite single-writer limits concurrency; fine for the case-study scale.
- Holiday `counties` stored comma-joined (documented simplification).
- Holiday delivery analysis is observational, not causal.
- Auth model is a single staff/admin tier (no fine-grained RBAC).
- The index experiment honestly reports **no** plan change for the
  id-joined compliance query (`reports/index_query_plan.txt`).
- Chunk-size warning from Vite is cosmetic (Recharts bundle).

## Reports & evidence map

| Checklist item | Evidence |
|---|---|
| pytest passes (41) | `reports/pytest_report.txt` |
| flake8 clean | `reports/flake8_report.txt` |
| Cleaning (1,819 raw → 1,494 cleaned) | `reports/data_quality_report.txt`, `data/cleaned/` |
| ETL idempotent | run `run_etl` twice; test `test_etl_fallback_is_idempotent` |
| Compliance SQL = Pandas (34) | `reports/compliance_crosscheck.txt` |
| Index plans | `reports/index_query_plan.txt` |
| PDF report | `reports/MediQuick_Project_Report.pdf` |
| Architecture/design/viva | `docs/` |

## Screenshots
Dashboard
<img width="1917" height="1007" alt="image" src="https://github.com/user-attachments/assets/776bf4f0-594c-495a-a19d-c1631424e125" />
Medicines
<img width="1917" height="982" alt="image" src="https://github.com/user-attachments/assets/3a2480b6-44ef-43aa-a059-db4041368c3e" />
Customers 
<img width="1917" height="1021" alt="image" src="https://github.com/user-attachments/assets/160eed9d-21d8-409c-9cf0-83fbb404f5d0" />
Analytics
<img width="1917" height="1035" alt="image" src="https://github.com/user-attachments/assets/148eaaca-4b86-420f-ba02-468a308c2f9a" />



