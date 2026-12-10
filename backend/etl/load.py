"""ETL load step: upsert holidays into SQLite (idempotent)."""
import logging

from etl.models import Holiday

logger = logging.getLogger("mediquick.etl")


def load_holidays(df):
    """Insert-or-update each holiday; re-running creates no duplicates."""
    created = updated = skipped = 0
    for _, row in df.iterrows():
        obj, was_created = Holiday.objects.update_or_create(
            date=row["date"], name=row["name"],
            country_code=row["country_code"],
            defaults={
                "local_name": row["local_name"],
                "global_flag": bool(row["global_flag"]),
                "counties": str(row["counties"] or ""),
            },
        )
        if was_created:
            created += 1
        else:
            updated += 1
        _ = obj, skipped
    logger.info("ETL load complete: created=%s updated=%s total_rows=%s",
                created, updated, len(df))
    return {"created": created, "updated": updated, "rows": len(df)}
