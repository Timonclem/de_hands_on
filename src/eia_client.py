import requests
import logging
from datetime import date, timedelta

EIA_URL = "https://api.eia.gov/v2/petroleum/pri/spt/data/"

WTI_QUERY = {
    "frequency": "daily",
    "data[0]": "value",
    "facets[series][]": "RWTC",
    "sort[0][column]": "period",
    "sort[0][direction]": "asc",
    "length": 5000
}

logger = logging.getLogger(__name__)

# def get_api_key() -> str:
#     """Read the EIA API key from the Databricks secret scope (only callable inside a notebook/compute context)."""
#     return dbutils.secrets.get("de-hands-on", "eia-api-kay")

def fetch_wti(api_key: str, start: str) -> list[dict]:
    """Return daily WTI spot-price records from EIA from start date onward."""
    params = WTI_QUERY | {"api_key": api_key, "start": start}
    response = requests.get(url=EIA_URL, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()
    data = payload["response"]["data"]
    total = int(payload["response"]["total"])
    logger.info("Fetched %d WTI records from EIA starting %s", len(data), start)
    if total > len(data):
        logger.warning("EIA returned %d of %d records; pagination needed", len(data), total)
    return data

def next_start_date(last_period: str | None, default: str ="2026-01-01") -> str:
    """Return the first date to fetch: default if nothing is loaded yet, else the day after last_period."""
    if last_period is None:
        return default
    return (date.fromisoformat(last_period) + timedelta(days=1)).isoformat()