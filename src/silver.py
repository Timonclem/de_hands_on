import logging
from pyspark.sql import DataFrame, functions as F
from pyspark.sql.window import Window
from delta.tables import DeltaTable

PRODUCTION_KEYS = ["well_id", "date"]
WTI_KEYS = ["series", "period"]

logger = logging.getLogger(__name__)

def keep_latest(df: DataFrame, keys: list[str]) -> DataFrame:
    """Keep the most recently ingested row per key (ties broken by source file)."""
    w = Window.partitionBy(*keys).orderBy(F.desc("_ingested_at"), F.desc("_source_file"))
    return df.withColumn("_rn", F.row_number().over(w)).filter(F.col("_rn") == 1).drop("_rn")

def clean_production(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Type, clean and deduplicate Bronze production rows; return (valid, rejects)."""
    df = df.withColumns({
        "well_id": F.upper(F.trim(F.col("well_id"))),
        "date": F.expr("try_cast(date as DATE)"),
        "oil_bbl": F.expr("try_cast(oil_bbl as DOUBLE)"),
        "gas_mcf": F.expr("try_cast(gas_mcf as DOUBLE)")
    })
    df = keep_latest(df, PRODUCTION_KEYS)
    df = df.withColumn("reason", 
                       F.when(F.col("well_id").isNull() | (F.col("well_id") == ""), "missing well_id")
                        .when(F.col("date").isNull(), "missing/invalid date")
                        .when(F.col("oil_bbl").isNull(), "missing/invalid oil_bbl")
                        .when(F.col("oil_bbl") < 0, "negative oil_bbl")
                        .when(F.col("gas_mcf").isNull(), "missing/invalid gas_mcf")
                        .when(F.col("gas_mcf") < 0, "negative gas_mcf")
        )

    valid = df.filter(F.col("reason").isNull()).drop("reason", "_rescued_data")
    rejects = df.filter(F.col("reason").isNotNull())
    return valid, rejects

def clean_wti(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Type and deduplicate Bronze WTI rows; return (valid, rejects)."""
    df = df.withColumns({
        "period": F.expr("try_cast(period as DATE)"),
        "value": F.expr("try_cast(value as DOUBLE)")
    })
    df = keep_latest(df, WTI_KEYS)
    df = df.withColumn("reason", 
                       F.when(F.col("period").isNull(), "missing/invalid period")
                        .when(F.col("value").isNull(), "missing/invalid value")
        )

    valid = df.filter(F.col("reason").isNull()).drop("reason", "_rescued_data")
    rejects = df.filter(F.col("reason").isNotNull())
    return valid, rejects

def merge_to_silver(spark, df: DataFrame, table: str, keys: list[str]) -> None:
    """Merge data from source if target table exists, else create new target table."""
    if spark.catalog.tableExists(table):
        (
            DeltaTable.forName(spark, table).alias("t")
            .merge(df.alias("s"), " AND ".join(f"t.{k} = s.{k}" for k in keys))
            .whenMatchedUpdateAll()
            .whenNotMatchedInsertAll()
            .execute()
        )
        logger.info("Merged into %s on %s", table, keys)
    else:
        df.write.format("delta").saveAsTable(table)
        logger.info("Created %s", table)