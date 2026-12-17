from unittest.mock import MagicMock, patch

import pytest

from src.eia_client import fetch_wti

from src.eia_client import next_start_date

def test_returns_default_when_nothing_loaded():
    assert next_start_date(None) == "2026-01-01"

def test_returns_day_after_last_period():
    assert next_start_date("2026-12-05") == "2026-12-06"

def test_rolls_over_year_end():
    assert next_start_date("2026-12-31") == "2027-01-01"

def test_returns_custom_default():
    assert next_start_date(None, "2025-06-01") == "2025-06-01"


def make_response(status: int, payload: dict | None = None) -> MagicMock:
    """Build a fake requests.Response with the given status and JSON body."""
    resp = MagicMock()
    resp.status_code = status
    resp.ok = 200 <= status < 300
    resp.json.return_value = payload or {}
    return resp


GOOD = make_response(200, {"response": {"total": "2", "data": [
    {"period": "2026-12-01", "value": 68.1},
    {"period": "2026-12-02", "value": 67.9},
]}})


@patch("src.eia_client.time.sleep")
@patch("src.eia_client.requests.get")
def test_success_returns_records(mock_get, mock_sleep):
    mock_get.return_value = GOOD
    records = fetch_wti("test-key", "2026-12-01")
    assert len(records) == 2
    assert records[0]["period"] == "2026-12-01"
    mock_sleep.assert_not_called()


@patch("src.eia_client.time.sleep")
@patch("src.eia_client.requests.get")
def test_403_fails_immediately_without_retry(mock_get, mock_sleep):
    mock_get.return_value = make_response(403)
    with pytest.raises(RuntimeError, match="HTTP 403"):
        fetch_wti("test-key", "2026-12-01")
    assert mock_get.call_count == 1          # tried once, no retries
    mock_sleep.assert_not_called()


@patch("src.eia_client.time.sleep")
@patch("src.eia_client.requests.get")
def test_502_is_retried_then_succeeds(mock_get, mock_sleep):
    mock_get.side_effect = [make_response(502), GOOD]   # first call fails, second succeeds
    records = fetch_wti("test-key", "2026-12-01")
    assert len(records) == 2
    assert mock_get.call_count == 2
    mock_sleep.assert_called_once_with(2.0)             # waited the first backoff


@patch("src.eia_client.time.sleep")
@patch("src.eia_client.requests.get")
def test_gives_up_after_max_attempts_without_leaking_key(mock_get, mock_sleep):
    mock_get.return_value = make_response(502)
    with pytest.raises(RuntimeError) as exc:
        fetch_wti("super-secret-key", "2026-12-01")
    assert "after 3 attempts" in str(exc.value)
    assert "super-secret-key" not in str(exc.value)     # the secret never appears
    assert mock_get.call_count == 3