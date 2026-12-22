from datetime import datetime
from pyspark.testing import assertDataFrameEqual
from src.silver import clean_production, clean_wti, keep_latest

PROD_SCHEMA = "well_id string, date string, oil_bbl string, gas_mcf string, _ingested_at timestamp, _source_file string"
T1 = datetime(2026, 12, 1, 7, 0)
T2 = datetime(2026, 12, 2, 7, 0)

def reasons(df):
    """Return {(well_id, date): reason} for a small rejects DataFrame."""
    return {(r["well_id"], str(r["date"])): r["reason"] for r in df.collect()}

def test_invalid_oil_is_rejected(spark):
    df = spark.createDataFrame([("W-1", "2026-11-01", "n/a", "100", T1, "f1.csv")], PROD_SCHEMA)
    valid, rejects = clean_production(df)
    assert valid.count() == 0
    assert reasons(rejects) == {("W-1", "2026-11-01"): "missing/invalid oil_bbl"}

def test_negative_oil_is_rejected(spark):
    df = spark.createDataFrame([("W-1", "2026-11-01", "-5", "100", T1, "f1.csv")], PROD_SCHEMA)
    _, rejects = clean_production(df)
    assert reasons(rejects) == {("W-1", "2026-11-01"): "negative oil_bbl"}

def test_ids_are_normalized_before_dedup(spark):
    df = spark.createDataFrame([
        (" w-1 ", "2026-11-01", "100", "10", T1, "f1.csv"),
        ("W-1",   "2026-11-01", "120", "12", T2, "f2.csv"),   # same well/day, newer
    ], PROD_SCHEMA)
    valid, _ = clean_production(df)
    rows = valid.collect()
    assert len(rows) == 1
    assert rows[0]["well_id"] == "W-1"
    assert rows[0]["oil_bbl"] == 120.0                        # the newer row won

def test_keep_latest_keeps_newest_per_key(spark):
    df = spark.createDataFrame([
        ("A", 1, T1, "f1"), ("A", 2, T2, "f2"), ("B", 3, T1, "f1"),
    ], "k string, v int, _ingested_at timestamp, _source_file string")
    expected = spark.createDataFrame([
        ("A", 2, T2, "f2"), ("B", 3, T1, "f1"),
    ], "k string, v int, _ingested_at timestamp, _source_file string")
    assertDataFrameEqual(keep_latest(df, ["k"]), expected)

def test_negative_wti_price_is_valid(spark):
    df = spark.createDataFrame(
        [("RWTC", "2020-04-20", "-36.98", T1, "f1.json")],
        "series string, period string, value string, _ingested_at timestamp, _source_file string",
    )
    valid, rejects = clean_wti(df)
    assert valid.count() == 1
    assert rejects.count() == 0