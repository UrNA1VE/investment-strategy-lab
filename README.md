# Cloud Investment Strategy Lab

Cloud Investment Strategy Lab is a containerized data analytics project for running simple rule-based investment backtests with public market data. It uses a FastAPI backend, a Streamlit frontend, Docker, GitHub Actions, Azure Container Registry, and Azure Container Apps.

## Completed Features

- Fetch `daily` or `hourly` stock price data from yfinance.
- Run rule-based backtests through FastAPI endpoints with persisted run history (`GET /api/history`).
- Configure buy and sell trading rules (`moving_avg`, `daily_return`, `price`, `date_gap`) and sizing (`cash_percent`, `position_percent`, `fixed_shares`) from a compact Streamlit sidebar (`1. Ingestion & Capital` + `2. Strategy Rules`) that auto-runs a default scenario on first load.
- Review a 6-card KPI summary strip (`Initial Capital`, `Final Value`, `Strategy Return`, `Buy & Hold Return`, `Max Drawdown`, `Executed / Total Signals`).
- Explore interactive Altair visualizations on the **Strategy & KPI Dashboard** tab:
  - Price chart with active MA/price thresholds and `BUY` / `SELL` markers (plus optional `INVALID` signal overlay).
  - Strategy equity curve vs. Buy-and-Hold benchmark.
  - Capital allocation stacked area chart (`Invested Equity` vs. `Cash Reserve`).
  - Portfolio peak-to-trough drawdown (`%`) chart.
- Inspect and export runs on the **Signal Audit & Compare** tab:
  - Filter trade/signal logs by status (`BUY`, `SELL`, `INVALID`) and download daily valuation & signal audit CSVs.
  - View persisted backtest history (`ticker`, date range, rule specification, metrics) and overlay cumulative return curves across multiple runs.
- Run the backend and frontend locally as separate services or with Docker Compose.
- Deploy backend and frontend containers to Azure Container Apps via GitHub Actions.

## Architecture

```text
Streamlit Frontend
Sidebar controls, KPI strip, interactive Altair dashboard, signal audit & run comparison
        |
        v
FastAPI Backend
API routes (/api/prices, /api/backtest, /api/history) and request validation
        |
        v
Domain Layer
Stock, Account, Portfolio, Trade, RuleStrategy
        |
        v
Market Data & Storage
yfinance stock price data + JSON backtest history
        |
        v
Cloud
Docker, Azure Container Registry, Azure Container Apps, GitHub Actions
```

## Why Class-Based Design

The backend uses class-based domain objects for accounts, stocks, portfolios, trades, conditions, sizing, and rule strategies. This keeps the current version small while making the core backtesting logic easier to extend.

## Backend

The FastAPI backend includes:

- Health check endpoint (`GET /health`)
- Price data endpoint (`GET /api/prices`)
- Backtest endpoint (`POST /api/backtest`)
- History endpoint (`GET /api/history`) with run metadata (`ticker`, `start_date`, `end_date`, `data_type`, `strategy_summary`) and `daily_values`
- `Stock` base class (`DailyStock` and `HourlyStock`)
- `Portfolio` daily backtest loop
- `RuleStrategy` with condition (`moving_avg`, `daily_return`, `price`, `date_gap`), action (`BUY`, `SELL`), and sizing (`cash_percent`, `position_percent`, `fixed_shares`)
- Portfolio and account summary methods

## Local Backend Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open:

```text
http://127.0.0.1:8000/health
```

Expected response:

```json
{
  "status": "ok",
  "service": "cloud-investment-strategy-lab"
}
```

## Price Data Endpoint

```text
GET /api/prices?stock_name=AAPL&start=2024-01-01&end=2024-01-31&data_type=daily
```

Supported `data_type` values:

- `daily`
- `hourly`

## Local Frontend Setup

Start the backend first, then run Streamlit from the project root:

```bash
source backend/.venv/bin/activate
pip install -r frontend/requirements.txt
streamlit run frontend/streamlit_app.py
```

Then open:

```text
http://127.0.0.1:8501
```

## Docker Compose

Run both services locally:

```bash
docker compose -f deployment/docker-compose.yml up --build
```

## Azure Deployment

The project has been deployed with:

- Azure Container Registry: `qkwinvestmentlabacr`
- Backend Azure Container App: `investment-strategy-backend`
- Frontend Azure Container App: `investment-strategy-frontend`
- Resource group: `portfolio-rg`

The repository includes a manual GitHub Actions workflow for building and
deploying the backend and frontend Docker images:

```text
.github/workflows/deploy-azure-container-apps.yml
```

Setup notes live in:

```text
deployment/github-actions-azure.md
```
