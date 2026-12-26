from pyspark import pipelines as dp
from src.gold import daily_production, well_summary, price_as_of

CATALOG = spark.conf.get("catalog")

def silver(name: str):
    """Read a Silver table from the configured catalog."""
    return spark.read.table(f"{CATALOG}.silver.{name}")

@dp.materialized_view(name="daily_production", comment="Total oil, gas and producing wells per day.")
@dp.expect_or_drop("valid_date", "date IS NOT NULL")
def gold_daily_production():
    return daily_production(silver("well_production"))

@dp.materialized_view(name="well_summary", comment="Per-well totals, producing days, first/last date and average oil/gas per day.")
@dp.expect_or_drop("valid_well_id", "well_id IS NOT NULL")
@dp.expect("has_producing_days", "producing_days > 0")
def gold_well_summary():
    return well_summary(silver("well_production"))

@dp.materialized_view(name="daily_well_revenue", comment="Daily well production priced at the latest WTI on or before each date")
@dp.expect("price_available", "wti_price IS NOT NULL")
@dp.expect_or_fail("non_negative_oil", "oil_bbl >= 0")
def gold_daily_well_revenue():
    return price_as_of(silver("well_production"), silver("eia_wti"))