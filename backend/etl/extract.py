"""ETL extract step: Nager.Date public holidays for India (IN)."""
import logging
import time

import requests

logger = logging.getLogger("mediquick.etl")

API_TEMPLATE = "https://date.nager.at/api/v3/PublicHolidays/{year}/IN"


def extract_holidays(year, retries=3, timeout=10, session=None):
    """Fetch holidays for one year with retry/timeout handling.

    Raises requests.RequestException after exhausting retries so the
    pipeline can fall back to the documented sample CSV.
    """
    url = API_TEMPLATE.format(year=year)
    session = session or requests
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(url, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            logger.info("Extracted %s holiday records for %s",
                        len(data), year)
            return data
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            logger.warning("Attempt %s/%s failed for %s: %s",
                           attempt, retries, url, exc)
            if attempt < retries:
                time.sleep(1.5 * attempt)
    raise last_exc


def extract_years(years, **kwargs):
    rows = []
    for year in years:
        rows.extend(extract_holidays(year, **kwargs))
    return rows
