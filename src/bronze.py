import os
import logging
import shutil
from pyspark.sql import functions as F

logger = logging.getLogger(__name__)

def ingest_to_bronze(spark, source: dict, base: str) -> int:
    """Ingest data from raw files into bronze layer table"""

    logger.info("Ingesting %s from %s", source["name"], source["path"])
    df = (
            spark.readStream.format("cloudFiles")
            .option("cloudFiles.format", source["format"])
            .option("cloudFiles.schemaLocation", f"{base}/_schemas/{source['name']}")
            .options(**source["options"])
            .load(source["path"])
    )
    df = (
        df.withColumn("_ingested_at", F.current_timestamp())
            .withColumn("_source_file", F.col("_metadata.file_path"))
    )
    (
        df.writeStream
        .option("checkpointLocation", f"{base}/_checkpoints/{source['name']}")
        .trigger(availableNow=True)          # required on serverless
        .toTable(source["table"])
        .awaitTermination()
    )
    row_count = spark.table(source["table"]).count()
    logger.info("Finished %s: %s now has %d rows", source["name"], source["table"], row_count)
    return row_count

def has_files(path: str) -> bool:
    """Return True if path exists and contains at least one file."""
    return os.path.isdir(path) and any(
        not name.startswith(("_", ".")) for name in os.listdir(path)
    )

def reset_source(spark, source: dict, base: str) -> None:
    """Drop a source's Bronze table and its Auto Loader state so it reloads from scratch."""
    spark.sql(f"DROP TABLE IF EXISTS {source['table']}")
    for folder in (f"{base}/_checkpoints/{source['name']}", f"{base}/_schemas/{source['name']}"):
        shutil.rmtree(folder, ignore_errors=True)
    logger.warning("Reset %s: dropped %s and cleared its Auto Loader state",
                   source["name"], source["table"])

def run_sources(spark, sources: list[dict], base: str) -> dict:
    """Ingest each source into Bronze, isolating failures; return succeeded counts and skipped/failed names."""
    
    succeeded, failed, skipped = {}, [], []

    for source in sources:
        if not has_files(source["path"]):
            logger.warning("No files in %s yet, skipping %s", source["path"], source["name"])
            skipped.append(source["name"])
            continue
        try:
            succeeded[source["name"]] = ingest_to_bronze(spark, source, base)
        except Exception:
            logger.exception("Failed to ingest %s", source["name"])
            failed.append(source["name"])
    logger.info("Run summary: succeeded=%s failed=%s skipped=%s", succeeded, failed, skipped)
    return {"succeeded": succeeded, "skipped": skipped, "failed": failed}