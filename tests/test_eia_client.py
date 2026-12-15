from src.eia_client import next_start_date

def test_returns_default_when_nothing_loaded():
    assert next_start_date(None) == "2026-01-01"

def test_returns_day_after_last_period():
    assert next_start_date("2026-12-05") == "2026-12-06"

def test_rolls_over_year_end():
    assert next_start_date("2026-12-31") == "2027-01-01"

def test_returns_custom_default():
    assert next_start_date(None, "2025-06-01") == "2025-06-01"