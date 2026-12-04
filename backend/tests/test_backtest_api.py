from datetime import date

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app


def test_backtest_endpoint_runs_portfolio_backtest(monkeypatch, tmp_path) -> None:
    history_path = tmp_path / "backtests.json"
    monkeypatch.setattr("app.data.backtest_history.STORAGE_DIR", tmp_path)
    monkeypatch.setattr("app.data.backtest_history.BACKTEST_HISTORY_PATH", history_path)

    raw_data = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
            "Open": [100.0, 95.0, 110.0],
            "High": [100.0, 95.0, 110.0],
            "Low": [100.0, 95.0, 110.0],
            "Close": [100.0, 95.0, 110.0],
            "Adj Close": [100.0, 95.0, 110.0],
            "Volume": [1000000, 1000000, 1000000],
        }
    ).set_index("Date")

    monkeypatch.setattr("app.domain.stock.yf.download", lambda **kwargs: raw_data)

    client = TestClient(app)
    response = client.post(
        "/api/backtest",
        json={
            "ticker": "aapl",
            "start_date": date(2024, 1, 1).isoformat(),
            "end_date": date(2024, 1, 5).isoformat(),
            "initial_capital": 1000,
            "data_type": "daily",
            "strategies": [
                {
                    "name": "buy_one_share",
                    "condition": {
                        "type": "date_gap",
                        "gap": 10,
                    },
                    "action": "BUY",
                    "sizing": {
                        "type": "fixed_shares",
                        "unit": 1,
                    },
                }
            ],
        },
    )

    body = response.json()

    assert response.status_code == 200
    assert body["summary"]["initial_capital"] == 1000
    assert body["summary"]["trade_count"] == 1
    assert body["daily_values"][-1]["total_value"] == 1010
    assert body["trades"][0]["side"] == "BUY"

    history_resp = client.get("/api/history")
    assert history_resp.status_code == 200
    records = history_resp.json()
    assert len(records) == 1
    assert records[0]["ticker"] == "AAPL"
    assert records[0]["data_type"] == "daily"
    assert "BUY:" in records[0]["strategy_summary"]
    assert len(records[0]["daily_values"]) == 3
