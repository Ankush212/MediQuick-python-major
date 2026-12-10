"""Pandas data-cleaning pipeline for raw medicine / batch records.

Decisions (also documented in docs/DATABASE_DESIGN.md):
- Names: strip whitespace, collapse internal spaces, title-case.
- Duplicates: same normalised (name, brand, generic_name) AND same batch
  number is an exact duplicate; same normalised medicine identity with a
  different batch is a legitimate separate lot, so dedup keys on
  (normalised_name, brand_normalised, batch_number).
- Dates: pd.to_datetime with errors='coerce' handles mixed formats.
- Missing expiry: NEVER invented. Rows without a parseable expiry are
  quarantined (expiry_status='Unknown (quarantined)') and excluded from
  sellable stock.
- Numerics: coerced to numbers; negative/zero quantity or price rows are
  quarantined as invalid.
- Engineered columns: days_until_expiry, expiry_status, stock_status,
  revenue, order_month, order_year, is_prescription_required (mapped from
  the source flag text).
"""
import logging

import pandas as pd

logger = logging.getLogger("mediquick.cleaning")


def _norm_text(series):
    return (
        series.astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.title()
    )


def clean_medicines(raw):
    df = raw.copy()
    report = {"input_rows": len(df)}
    df["medicine_name"] = _norm_text(df["medicine_name"])
    df["brand"] = _norm_text(df["brand"].fillna(""))
    df["generic_name"] = _norm_text(df["generic_name"].fillna(""))
    df["category"] = _norm_text(df["category"].fillna("Uncategorised"))

    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["expiry_date"] = pd.to_datetime(
        df["expiry_date"], errors="coerce", format="mixed", dayfirst=True)
    df["manufacturing_date"] = pd.to_datetime(
        df["manufacturing_date"], errors="coerce", format="mixed",
        dayfirst=True)

    before = len(df)
    df = df.drop_duplicates(
        subset=["medicine_name", "brand", "batch_number"], keep="first")
    report["duplicates_removed"] = before - len(df)

    invalid_price = df["unit_price"].isna() | (df["unit_price"] <= 0)
    invalid_qty = df["quantity"].isna() | (df["quantity"] < 0)
    df["quarantine_reason"] = ""
    df.loc[invalid_price, "quarantine_reason"] = "Invalid unit price"
    df.loc[invalid_qty & (df["quarantine_reason"] == ""),
           "quarantine_reason"] = "Invalid quantity"
    df.loc[df["expiry_date"].isna() & (df["quarantine_reason"] == ""),
           "quarantine_reason"] = "Missing/unparseable expiry date"
    report["quarantined_rows"] = int((df["quarantine_reason"] != "").sum())

    cleaned = df[df["quarantine_reason"] == ""].copy()
    quarantined = df[df["quarantine_reason"] != ""].copy()

    today = pd.Timestamp.today().normalize()
    cleaned["days_until_expiry"] = (
        cleaned["expiry_date"] - today).dt.days
    cleaned["expiry_status"] = pd.cut(
        cleaned["days_until_expiry"],
        bins=[-10**9, -1, 30, 60, 10**9],
        labels=["Expired", "Expiring within 30 days",
                "Expiring within 60 days", "OK"],
    ).astype(str)
    cleaned["stock_status"] = pd.cut(
        cleaned["quantity"], bins=[-1, 0, 10, 10**9],
        labels=["Out of stock", "Low stock", "In stock"],
    ).astype(str)
    cleaned["revenue"] = cleaned["unit_price"] * cleaned["quantity"]
    cleaned["order_month"] = cleaned["manufacturing_date"].dt.month
    cleaned["order_year"] = cleaned["manufacturing_date"].dt.year
    cleaned["is_prescription_required"] = (
        cleaned["prescription_required"].astype(str).str.strip().str.lower()
        .isin(["true", "yes", "y", "1"]))
    report["cleaned_rows"] = len(cleaned)
    logger.info("Cleaning report: %s", report)
    return cleaned, quarantined, report


def write_outputs(cleaned, quarantined, report, cleaned_dir, report_path):
    from pathlib import Path
    cleaned_dir = Path(cleaned_dir)
    cleaned_dir.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(cleaned_dir / "cleaned_medicines.csv", index=False)
    quarantined.to_csv(
        cleaned_dir / "quarantined_records.csv", index=False)
    pd.DataFrame(
        [report], index=["value"]).T.rename_axis(
        "metric").reset_index().to_csv(
        cleaned_dir / "cleaning_summary.csv", index=False)
    # groupby / merge demonstration data also written for SQL cross-checks
    summary = cleaned.groupby("category", dropna=False).agg(
        records=("medicine_name", "count"),
        total_revenue=("revenue", "sum"),
        avg_price=("unit_price", "mean"),
    ).reset_index()
    summary.to_csv(cleaned_dir / "category_summary.csv", index=False)

    lines = [
        "MediQuick data quality report",
        "=============================",
        "",
    ]
    for key, value in report.items():
        lines.append(f"{key}: {value}")
    lines += [
        "",
        "Decisions:",
        "- Duplicate strategy: drop_duplicates on normalised "
        "(medicine_name, brand, batch_number), keep first.",
        "- Missing expiry dates are quarantined, never invented.",
        "- Invalid prices/quantities are quarantined.",
        "- Dates parsed with pandas.to_datetime (mixed formats).",
        "- Engineered: days_until_expiry, expiry_status, stock_status, "
        "revenue, order_month, order_year, is_prescription_required.",
    ]
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    Path(report_path).write_text("\n".join(lines), encoding="utf-8")
    return summary
