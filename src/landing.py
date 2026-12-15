import csv
import os
import logging
import json
import shutil
from datetime import datetime, timezone
from pyspark.sql import functions as F

logger = logging.getLogger(__name__)

def write_daily_csvs(by_date: dict[str, list[dict]], folder: str) -> list[str]:
    """Write one CSV per date into folder and return the paths written."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for date, records in by_date.items():
        path = f"{folder}/{date}.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
        logger.info("Wrote %s (%d rows)", path, len(records))
        paths.append(path)
    return paths

def write_json_lines(records: list[dict], path: str) -> str:
    """Write records to path as JSON Lines (one object per line) and return the path."""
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