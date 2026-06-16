from unittest.mock import MagicMock, patch

import pytest

from shared.fetch_rate import fetch_rate


def _mock_response(rates: dict) -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {"amount": 1.0, "base": "USD", "date": "2026-01-01", "rates": rates}
    return resp


def test_fetch_rate_returns_rows(tmp_path):
    with patch("shared.fetch_rate.requests.get", return_value=_mock_response({"EUR": 0.92, "GBP": 0.79})):
        rows = fetch_rate(base="USD", targets=["EUR", "GBP"], db_path=str(tmp_path / "test.db"))

    assert len(rows) == 2
    assert {r["currency"] for r in rows} == {"EUR", "GBP"}
    assert all(r["base"] == "USD" for r in rows)
    assert all(r["rate"] > 0 for r in rows)
    assert all(r["fetched_at"] for r in rows)


def test_fetch_rate_persists_to_sqlite(tmp_path):
    import sqlite3

    db = str(tmp_path / "test.db")
    with patch("shared.fetch_rate.requests.get", return_value=_mock_response({"EUR": 0.92})):
        fetch_rate(base="USD", targets=["EUR"], db_path=db)

    with sqlite3.connect(db) as conn:
        rows = conn.execute("SELECT base, currency, rate FROM rates").fetchall()
    assert rows == [("USD", "EUR", 0.92)]


def test_fetch_rate_raises_on_http_error(tmp_path):
    resp = MagicMock()
    resp.raise_for_status.side_effect = Exception("503 Service Unavailable")

    with patch("shared.fetch_rate.requests.get", return_value=resp):
        with pytest.raises(Exception, match="503"):
            fetch_rate(db_path=str(tmp_path / "test.db"))
