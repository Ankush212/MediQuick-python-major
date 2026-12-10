"""Generate reports/MediQuick_Project_Report.pdf (2-3 pages) via ReportLab."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "MediQuick_Project_Report.pdf"

styles = getSampleStyleSheet()
title = ParagraphStyle("t", parent=styles["Title"], fontSize=19,
                       textColor=colors.HexColor("#065f46"))
h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=13,
                    textColor=colors.HexColor("#065f46"), spaceBefore=10,
                    spaceAfter=4)
body = ParagraphStyle("b", parent=styles["BodyText"], fontSize=10,
                      leading=14, alignment=4)
center = ParagraphStyle("c", parent=body, alignment=TA_CENTER)


def P(text, style=body):
    return Paragraph(text, style)


def build():
    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title="MediQuick Project Report", author="MediQuick (Case Study 8)")
    story = [
        P("MediQuick — Online Pharmacy Inventory and Order Management", title),
        P("Case Study No. 8 · Full-Stack Academic Project Report", center),
        Spacer(1, 6),
        P("Problem and solution", h1),
        P("Pharmacies that track stock in registers or spreadsheets routinely "
          "dispense expired medicines, sell prescription-only medicines without "
          "verification, oversell stock, and lack revenue/expiry visibility. "
          "MediQuick solves this with a React dashboard backed by a Django REST "
          "API over a normalised SQLite database. Stock is held per batch; order "
          "allocation follows FEFO (first-expiry-first-out) and can never select "
          "an expired or unknown-expiry lot. Prescription-only orders require a "
          "prescription passing the <b>RX-PUN-YYYY-NNNNNN</b> regex, verified, "
          "unexpired and belonging to the customer. Order creation is atomic — "
          "any failure rolls back everything, so overselling is impossible."),
        P("Design decisions", h1),
        P("Django app-per-domain layout (medicines, batches, customers, "
          "prescriptions, orders, analytics, etl) with business rules in a "
          "service layer shared by the API and tests. The React SPA contains no "
          "hardcoded statistics; every figure comes from an API. A separate "
          "menu-driven Python/sqlite3 CLI implements the same rules with "
          "parameterised SQL, as required by the brief. Authentication uses "
          "Django password hashing with DRF tokens issued from environment-based "
          "admin credentials; CORS is restricted to the local Vite origin."),
        P("ER diagram and normalisation", h1),
        P("Ten tables: Category, Medicine, Supplier, Batch, Customer, "
          "Prescription, Order, OrderItem, OrderDelivery and Holiday. Category "
          "1:M Medicine, Medicine 1:M Batch, Supplier 1:M Batch, Customer 1:M "
          "Prescription and Order, Prescription 1:M Order, Order 1:M OrderItem, "
          "Medicine/Batch 1:M OrderItem, Order 1:0..1 OrderDelivery. The schema "
          "is in 3NF: descriptive facts are stored once and referenced by foreign "
          "key (PRAGMA foreign_keys=ON everywhere). The deliberate exception is "
          "the unit-price snapshot on order lines, preserving invoice history "
          "when catalogue prices change. See docs/ER_DIAGRAM.md (Mermaid) and "
          "docs/DATABASE_DESIGN.md."),
        P("Data cleaning", h1),
        P("scripts/generate_and_clean.py creates 1,819 messy raw records "
          "(duplicates, whitespace/case noise, mixed date formats, missing "
          "expiries, invalid quantities). The Pandas pipeline normalises text, "
          "deduplicates on (normalised name, brand, batch), parses dates with "
          "to_datetime(format='mixed'), coerces numerics, engineers "
          "days-until-expiry, expiry/stock status, revenue and order month/year, "
          "and quarantines invalid rows — missing expiries are never invented. "
          "Result: 1,494 cleaned rows plus a full data-quality report."),
        P("ETL pipeline", h1),
        P("The Nager.Date API (PublicHolidays/{year}/IN) feeds "
          "etl/extract.py (retry/timeout), transform.py (Pandas) and load.py "
          "(idempotent upsert on the holiday UNIQUE constraint). Running it "
          "twice creates zero duplicates — verified live and in pytest. If the "
          "API is unreachable a documented CSV fallback is used automatically; "
          "in the sandbox the API returned non-JSON so the fallback path was "
          "exercised end-to-end."),
        P("SQL business analysis and compliance findings", h1),
        P("backend/database/queries.sql demonstrates INNER/LEFT/multi-table "
          "joins, GROUP BY/HAVING, CTEs, RANK() window functions and running "
          "totals. The view prescription_compliance_violations answers 'which "
          "prescription-only medicines were sold without a valid prescription?' "
          "by flagging missing, malformed, unverified, expired-at-order-date or "
          "wrong-customer prescriptions. On seeded data: 975 prescription-only "
          "items sold, 941 compliant, 34 violations (96.5%) — all 34 are "
          "labelled synthetic test scenarios proving detection; the live API "
          "prevents new violations. A Pandas re-implementation returns the "
          "identical count. The index experiment honestly records an unchanged "
          "EXPLAIN plan (primary-key lookup already optimal) rather than "
          "claiming a speedup."),
        P("Results", h1),
    ]
    data = [
        ["Check", "Result"],
        ["Seeded data", "1,500 medicines, 3,000 batches, 550 customers, "
         "1,100 prescriptions, 6,500 orders"],
        ["Tests", "41 pytest tests passing (FK, CRUD, regex, FEFO, "
         "rollback, auth, ETL, cleaning, compliance)"],
        ["Lint", "flake8 clean (max-line-length 100)"],
        ["Frontend", "Vite production build succeeds; dev server verified"],
        ["Live API smoke test", "login/dashboard/lists 200; OTC order 201; "
         "Rx-without-Rx 400; oversell 400"],
        ["ETL idempotency", "32 holidays loaded, 0 duplicates on re-run"],
        ["Compliance cross-check", "SQL view = Pandas = 34 violations"],
    ]
    table = Table(data, colWidths=[4.2 * cm, 12.3 * cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#065f46")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#a7f3d0")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#ecfdf5")]),
    ]))
    story += [
        table,
        P("Limitations", h1),
        P("Synthetic data only (no real patient records); SQLite write "
          "concurrency limits; holiday counties stored comma-joined; the "
          "holiday-delivery comparison is observational with uncontrolled "
          "confounders, so no causal claim is made; a single staff/admin "
          "auth tier rather than fine-grained RBAC."),
        P("AI tool disclosure", h1),
        P("AI assistance (an LLM coding assistant, Kilo) was used to scaffold "
          "and implement parts of this project — code, seed generation, SQL, "
          "tests and documentation drafts — under human direction. All code "
          "was executed and verified locally: migrations, seeding, pytest, "
          "flake8, live API calls and the frontend build; reports in reports/ "
          "are genuine outputs. No credentials or real personal data are "
          "included, and the student remains responsible for explaining the "
          "submission (docs/VIVA_QUESTIONS.md)."),
        Spacer(1, 10),
        P("MediQuick · Case Study 8 · See README.md for setup (Windows 11 + macOS).",
          center),
    ]
    doc.build(story)
    print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    build()
