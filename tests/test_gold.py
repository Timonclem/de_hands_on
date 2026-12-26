from datetime import date
from src.gold import daily_production, well_summary, price_as_of

PROD_SCHEMA = "well_id string, date date, oil_bbl double, gas_mcf double"

def test_daily_production_sums_wells_on_same_day(spark):
    prod = spark.createDataFrame(
        [
            ("W-1", date(2026, 11, 1), 100.0, 10.0),
            ("W-2", date(2026, 11, 1), 50.0, 5.0),
        ], PROD_SCHEMA
    )
    row = daily_production(prod).collect()[0]
    assert row["total_oil_bbl"] == 150.0
    assert row["total_gas_mcf"] == 15.0
    assert row["producing_wells"] == 2

def test_well_summary_counts_days_and_dates(spark):
    prod = spark.createDataFrame(
        [
            ("W-1", date(2026, 11, 1), 100.0, 10.0),
            ("W-1", date(2026, 11, 2), 110.0, 11.0),
            ("W-1", date(2026, 11, 4), 120.0, 12.0),
        ], PROD_SCHEMA
    )
    row = well_summary(prod).collect()[0]
    assert row["producing_days"] == 3
    assert row["first_prod_date"] == date(2026, 11, 1)
    assert row["last_prod_date"] == date(2026, 11, 4)
    assert row["total_oil_bbl"] == 330.0
    assert row["avg_oil_bbl_per_day"] == 110.0

def test_sunday_gets_friday_price(spark):
    prod = spark.createDataFrame(
        [("W-1", date(2026, 11, 1), 100.0, 10.0)], PROD_SCHEMA)           # Sunday
    prices = spark.createDataFrame([
        (date(2026, 10, 29), 70.0, "RWTC"),     # Thursday
        (date(2026, 10, 30), 72.0, "RWTC"),     # Friday: should win
        (date(2026, 10, 30), 80.0, "BRENT"),    # To test filter implementation
        (date(2026, 11, 2), 75.0, "RWTC"),      # Monday: after the production date, must NOT match
    ], "period date, value double, series string")
    result = price_as_of(prod, prices)
    assert result.count() ==1
    row = result.collect()[0]
    assert row["price_date"] == date(2026, 10, 30)
    assert row["wti_price"] == 72.0
    assert row["est_oil_revenue_usd"] == 7200.0