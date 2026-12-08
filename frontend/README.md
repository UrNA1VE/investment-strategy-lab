# Frontend

The Streamlit frontend provides an interactive analytics dashboard and signal audit workbench backed by the FastAPI service (`streamlit_app.py`, `strategy_form.py`, `analytics.py`, `charts.py`, `history_view.py`, and `api_client.py`).

## Run Locally

Start the FastAPI backend first:

```bash
cd /Users/qiankangwang/Desktop/investment-strategy-lab/backend
source .venv/bin/activate
uvicorn app.main:app --reload
```

In a second terminal, start Streamlit:

```bash
cd /Users/qiankangwang/Desktop/investment-strategy-lab
source backend/.venv/bin/activate
pip install -r frontend/requirements.txt
streamlit run frontend/streamlit_app.py
```

## Sidebar Controls

1. **Ingestion & Capital**: `Ticker`, `Capital ($)`, `Start Date`, `End Date`, and `Granularity` (`daily` / `hourly`).
2. **Strategy Rules**: Collapsible `BUY` and `SELL` rule settings (`moving_avg`, `daily_return`, `price`, `date_gap`, position sizing, and active date range).

On first load, the app automatically runs a default scenario (`AAPL`, 180 days, 20-day MA rule) and persists results across interactions in `st.session_state`.

## Views

- **KPI Summary Strip**: `Initial Capital`, `Final Value`, `Strategy Return` (with excess return vs. Buy & Hold), `Buy & Hold Return`, `Max Drawdown`, and `Executed / Total Signals`.
- **Strategy & KPI Dashboard**:
  - Interactive Altair price chart with active rule overlays and `BUY` / `SELL` markers (plus an optional toggle for blocked `INVALID` signals).
  - Strategy equity curve vs. Buy-and-Hold benchmark.
  - Capital allocation stacked area chart (`Invested Equity` vs. `Cash Reserve`).
  - Portfolio peak-to-trough drawdown (`%`) chart.
- **Signal Audit & Compare**:
  - Filterable signal execution table (`BUY`, `SELL`, `INVALID`) and CSV export buttons for daily portfolio valuation and trade audit logs.
  - Persisted backtest run log and multi-run cumulative return comparison chart.
