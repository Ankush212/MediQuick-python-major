# MediQuick — SQL Analysis

All queries live in `backend/database/queries.sql`. Run them with:

```powershell
cd backend
..\venv\Scripts\python.exe ..\scripts\run_sql_analysis.py   # index-plan report + sanity checks
..\venv\Scripts\python.exe ..\scripts\compliance_crosscheck.py  # SQL view vs Pandas
```

## Coverage

| Requirement | Where |
|---|---|
| INNER JOIN | Query 1 (orders × items × medicines × customers) |
| LEFT JOIN | Query 2 (medicines without batches) |
| Multi-table JOIN | Query 3 (revenue by category), compliance view |
| GROUP BY + aggregates | Queries 3, 4, 12, 13 |
| HAVING | Query 4 (months with ≥100 orders) |
| CTE | Queries 7 and 9 |
| Window RANK() | Query 8 (top-3 medicines per category) |
| Running total / LAG | Queries 7, 9 |
| Prescription compliance | Query 10 + view `prescription_compliance_violations` |
| Expiring inventory | Query 11 |
| Top-selling medicines | Query 12 |
| Monthly revenue | Query 13 |
| Holiday delivery comparison | Query 14 |

## Business question

> Which prescription-only medicines were sold without a valid prescription record?

A violation is an order line where the medicine requires a prescription and
any of: no linked prescription, invalid `RX-PUN-YYYY-NNNNNN` format,
prescription belongs to another customer, status ≠ `Verified`, or
prescription expired before the order date. The SQL view
`prescription_compliance_violations` (migration
`orders/migrations/0002_compliance_view.py`, and in `schema.sql`) returns
order id, order date, customer, medicine, prescription number/status and a
human-readable `violation_reason` per offending line.

Cross-check (`scripts/compliance_crosscheck.py` →
`reports/compliance_crosscheck.txt`): the equivalent Pandas implementation
returns the **same violation count** (34 on the seeded data: 975
prescription-only items sold, ~96.5% compliance). All 34 are labelled
`[SYNTHETIC TEST SCENARIO]` historical orders created only to prove the
detector works; the live order API prevents new violations.

## Index experiment (honest reporting)

`reports/index_query_plan.txt` records `EXPLAIN QUERY PLAN` before/after
creating `idx_rx_compliance_status_customer(status, customer_id)` for the
compliance join. On this dataset the planner already resolved the
prescription via its primary key, so the plan text is unchanged and **no
speedup is claimed** — the report explains this explicitly. The index is
still justified for unfiltered-by-id compliance scans (status-only
reporting), which the plan for that query shape would use.

## Holiday analysis caveat

Query 14 compares average delivery days for orders placed on holidays vs
ordinary days. This is observational: order mix, courier and day-of-week
confounders are not controlled, so no causal claim ("the holiday caused the
delay") is made anywhere in the project.
