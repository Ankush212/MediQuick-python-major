"""ETL pipeline orchestration: extract -> transform -> load (idempotent)."""
import logging
import os
from pathlib import Path

import requests

from etl.extract import extract_years
from etl.load import load_holidays
from etl.transform import load_fallback_csv, transform_holidays

logger = logging.getLogger("mediquick.etl")

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def default_years():
    raw = os.getenv("NAGER_HOLIDAY_YEARS", "2024,2025,2026")
    return [int(y) for y in raw.split(",") if y.strip()]


def fallback_csv_path():
    configured = os.getenv("HOLIDAY_FALLBACK_CSV", "../data/raw/holidays_fallback.csv")
    path = Path(configured)
    if not path.is_absolute():
        path = (BASE_DIR / configured).resolve()
    if not path.exists():
        path = PROJECT_ROOT / "data" / "raw" / "holidays_fallback.csv"
    return path


def run_pipeline(years=None, use_fallback=False):
    years = years or default_years()
    source = "nager.date API"
    try:
        if use_fallback:
            raise requests.RequestException("Fallback explicitly requested")
        raw = extract_years(years)
    except requests.RequestException as exc:
        path = fallback_csv_path()
        logger.warning("Nager.Date unavailable (%s); using fallback CSV %s",
                       exc, path)
        raw = load_fallback_csv(path)
        source = f"fallback CSV ({path})"
    df = transform_holidays(raw)
    result = load_holidays(df)
    result["source"] = source
    result["years"] = years
    logger.info("ETL pipeline finished: %s", result)
    return result
