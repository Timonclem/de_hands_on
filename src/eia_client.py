import requests
import logging
import time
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

RETRYABLE_STATUS = {500, 502, 503, 504}

logger = logging.getLogger(__name__)

def _get_with_retry(url: str, params: dict, max_attempts: int = 3, base_delay: float = 2.0) -> requests.Response:
    """GET url, retrying timeouts, connection errors and 5xx with exponential backoff; raise a secret-safe error otherwise."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.get(url, params=params, timeout=30)
        except (requests.Timeout, requests.ConnectionError) as err:
            reason = type(err).__name__
        else:
            if response.ok:
                return response
            if response.status_code not in RETRYABLE_STATUS:
                raise RuntimeError(f"EIA request failed with HTTP {response.status_code}") from None
            reason = f"HTTP {response.status_code}"

        if attempt == max_attempts:
            raise RuntimeError(f"EIA request failed after {max_attempts} attempts ({reason})") from None
        delay = base_delay * 2 ** (attempt - 1)
        logger.warning("EIA attempt %d/%d failed (%s); retrying in %.0fs", attempt, max_attempts, reason, delay)
        time.sleep(delay)
    raise AssertionError("unreachable")

def fetch_wti(api_key: str, start: str) -> list[dict]:
    """Return daily WTI spot-price records from EIA from start date onward."""
    params = WTI_QUERY | {"api_key": api_key, "start": start}
    response = _get_with_retry(url=EIA_URL, params=params)
    payload = response.json()
    data = payload["response"]["data"]
    total = int(payload["response"]["total"])
    logger.info("Fetched %d WTI records from EIA starting %s", len(data), start)
    if total > len(data):
        logger.warning("EIA returned %d of %d records; pagination needed", len(data), total)
    return data

def next_start_date(last_period: str | None, default: str = "2026-01-01") -> str:
    """Return the first date to fetch: default if nothing is loaded yet, else the day after last_period."""
    if last_period is None:
        return default
    return (date.fromisoformat(last_period) + timedelta(days=1)).isoformat()