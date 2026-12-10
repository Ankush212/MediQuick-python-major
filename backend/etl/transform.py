"""ETL transform step: raw Nager.Date JSON -> tidy Pandas DataFrame."""
import logging

import pandas as pd

logger = logging.getLogger("mediquick.etl")

COLUMNS = ["date", "local_name", "name", "country_code", "global_flag",
           "counties"]


def transform_holidays(raw_rows):
    """Normalise API records (or fallback CSV rows) into a DataFrame."""
    if not raw_rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame(raw_rows)
    # API keys may be camelCase (countryCode, global, counties) or the
    # fallback CSV may already use snake_case.
    rename = {}
    if "countryCode" in df.columns:
        rename["countryCode"] = "country_code"
    if "global" in df.columns:
        rename["global"] = "global_flag"
    if "localName" in df.columns:
        rename["localName"] = "local_name"
    df = df.rename(columns=rename)

    for col, default in [("local_name", ""), ("name", ""),
                         ("country_code", "IN"), ("counties", "")]:
        if col not in df.columns:
            df[col] = default
    if "global_flag" not in df.columns:
        df["global_flag"] = True

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    df["counties"] = df["counties"].apply(
        lambda v: ",".join(v) if isinstance(v, (list, tuple)) else (v or ""))
    df["global_flag"] = df["global_flag"].astype(str).str.lower().isin(
        ["true", "1", "yes"]).astype(bool) if df["global_flag"].dtype == object \
        else df["global_flag"].astype(bool)
    df = df[COLUMNS]
    df = df.dropna(subset=["date"])
    df = df.drop_duplicates(subset=["date", "name", "country_code"])
    logger.info("Transformed holidays: %s rows", len(df))
    return df


def load_fallback_csv(path):
    """Read the documented sample CSV fallback into raw row dicts."""
    df = pd.read_csv(path, dtype=str)
    return df.to_dict("records")
