from pyspark.sql import DataFrame, Window, functions as F

def daily_production(prod: DataFrame) -> DataFrame:
    """Total oil, gas and producing-well count per date"""
    return (prod.groupBy("date")
                .agg(
                    F.sum("oil_bbl").alias("total_oil_bbl"),
                    F.sum("gas_mcf").alias("total_gas_mcf"),
                    F.countDistinct("well_id").alias("producing_wells")
                )
    )

def well_summary(prod: DataFrame) -> DataFrame:
    """Per-well totals, producing days, first/last date and average oil/gas per day."""
    return (prod.groupBy("well_id")
                .agg(
                    F.sum("oil_bbl").alias("total_oil_bbl"),
                    F.sum("gas_mcf").alias("total_gas_mcf"),
                    F.countDistinct("date").alias("producing_days"),
                    F.min("date").alias("first_prod_date"),
                    F.max("date").alias("last_prod_date"),
                    F.round(F.avg("oil_bbl"), 2).alias("avg_oil_bbl_per_day"),
                    F.round(F.avg("gas_mcf"), 2).alias("avg_gas_mcf_per_day")
                )
    )

def price_as_of(prod: DataFrame, prices: DataFrame) -> DataFrame:
    """Attach the latest WTI price on or before each production date; add estimated oil revenue."""
    p = (prices.filter(F.col("series") == "RWTC")
         .select(F.col("period").alias("price_date"), F.col("value").alias("wti_price"))
        )

    # 1. Range join: each production row matches EVERY price on or before its date
    joined = prod.join(p, p["price_date"] <= prod["date"], "left")

    # 2. Keep only the latest of those prices per production row
    w = Window.partitionBy("well_id", "date").orderBy(F.desc("price_date"))
    latest = (joined.withColumn("_rn", F.row_number().over(w))
                    .filter(F.col("_rn") == 1)
                    .drop("_rn"))
    
    # 3. Revenue
    return latest.withColumn("est_oil_revenue_usd", F.round(F.col("oil_bbl") * F.col("wti_price"), 2))