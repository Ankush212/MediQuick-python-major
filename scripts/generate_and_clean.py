"""Generate messy raw medicine/batch data, then run the Pandas cleaner.

Usage:
    python scripts/generate_and_clean.py

Writes:
    data/raw/medicines_raw.csv          (>=1,000 messy rows)
    data/cleaned/cleaned_medicines.csv
    data/cleaned/cleaning_summary.csv
    data/cleaned/quarantined_records.csv
    data/cleaned/category_summary.csv
    reports/data_quality_report.txt
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from etl.cleaning import clean_medicines, write_outputs  # noqa: E402

NAMES = ["paracetamol", " PARACETAMOL ", "Paracetamol", "ibuprofen",
         "  Ibuprofen", "amoxicillin", "Cetirizine", "omeprazole",
         "metformin", "Atorvastatin", "losartan", "azITHROMYCIN",
         "diclofenac", "pantoprazole", "levothyroxine"]
BRANDS = ["mediONE", " PharmaCare ", "novaLIFE", "primeHEALTH", "EverCare"]
CATEGORIES = ["analgesic", " ANTIBIOTIC", "Antacid", "vitamin"]
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%b %d, %Y", "%Y/%m/%d"]


def fmt_date(d, fmt):
    return d.strftime(fmt)


def generate_raw(n=1800, seed=42):
    rng = random.Random(seed)
    today = date.today()
    rows = []
    for i in range(n):
        name = rng.choice(NAMES)
        strength = rng.choice(["250mg", "500mg", "650mg", "10mg", "20mg"])
        med_name = f"{name} {strength}"
        mfg = today - timedelta(days=rng.randint(10, 600))
        roll = rng.random()
        if roll < 0.08:
            expiry = ""  # missing
        elif roll < 0.12:
            expiry = "not-a-date"
        else:
            expiry = fmt_date(today + timedelta(days=rng.randint(-60, 800)),
                              rng.choice(DATE_FORMATS))
        qty_roll = rng.random()
        qty = rng.choice([0, 5, 50, 120, 300]) if qty_roll > 0.03 else -5
        price = round(rng.uniform(10, 900), 2) if rng.random() > 0.03 \
            else rng.choice([-10, "abc", ""])
        rows.append({
            "medicine_name": med_name,
            "brand": rng.choice(BRANDS),
            "generic_name": name.strip().title(),
            "category": rng.choice(CATEGORIES),
            "batch_number": f"RAW-{i:05d}",  # duplicates sprinkled below
            "manufacturing_date": fmt_date(mfg, rng.choice(DATE_FORMATS)),
            "expiry_date": expiry,
            "quantity": qty,
            "unit_price": price,
            "prescription_required": rng.choice(
                ["Yes", "no", "TRUE", "False", "y"]),
        })
        # sprinkle exact duplicate rows
        if i % 97 == 0 and rows:
            rows.append(dict(rows[-1]))
    return pd.DataFrame(rows)


def main():
    raw_path = ROOT / "data" / "raw" / "medicines_raw.csv"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw = generate_raw()
    raw.to_csv(raw_path, index=False)
    print(f"Wrote {len(raw)} raw rows -> {raw_path}")

    loaded = pd.read_csv(raw_path, dtype=str, keep_default_na=False)
    cleaned, quarantined, report = clean_medicines(loaded)
    write_outputs(
        cleaned, quarantined, report,
        cleaned_dir=ROOT / "data" / "cleaned",
        report_path=ROOT / "reports" / "data_quality_report.txt",
    )
    print(report)
    print(f"Cleaned: {len(cleaned)}  Quarantined: {len(quarantined)}")


if __name__ == "__main__":
    main()
