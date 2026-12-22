import csv
import os
import logging
import json
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

def write_csv(records: list[dict], path: str, overwrite: bool = False) -> str:
    """Write records to one CSV at path; skip (with a warning) if the file exists unless overwrite=True."""
    if os.path.exists(path) and not overwrite:
        logger.warning("%s already exists; not overwriting", path)
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    logger.info("Wrote %s (%d rows)", path, len(records))
    return path

def write_daily_csvs(by_date: dict[str, list[dict]], folder: str) -> list[str]:
    """Write one CSV per date into folder and return the paths written."""
    return [write_csv(records, f"{folder}/{date}.csv") for date, records in by_date.items()]

def write_json_lines(records: list[dict], path: str, overwrite: bool = False) -> str:
    """Write records to path as JSON Lines; skip (with a warning) if the file exists unless overwrite=True."""
    if os.path.exists(path) and not overwrite:
        logger.warning("%s already exists; not overwriting", path)
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    logger.info("Wrote %s (%d rows)", path, len(records))
    return path

def group_by(records: list[dict], field: str = "date") -> dict[str, list[dict]]:
    """Group records into a dict of field value -> list of records."""
    grouped = {}
    for rec in records:
        key = rec[field]
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(rec)
    return grouped

def land_records(records: list[dict], folder: str, prefix: str) -> str | None:
    """Write records as a new timestamped JSON lines file in folder; return its path or None if empty."""
    if not records:
        logger.info("No new records for %s; nothing to land", prefix)
        return None
    run_ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    path = f"{folder}/{prefix}_{run_ts}.json"
    write_json_lines(records, path)
    return path