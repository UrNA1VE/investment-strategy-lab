from __future__ import annotations

from datetime import date
from urllib.error import HTTPError, URLError

import pandas as pd
import streamlit as st

from analytics import (
    apply_default_state,
    build_portfolio_analytics,
    build_sensitivity_configs,
    describe_rule,
    prepare_price_frame,
)
from api_client import get_json, post_json
from charts import (
    benchmark_equity_chart,
    capital_allocation_chart,
    drawdown_chart,
    price_and_signals_chart,
    sensitivity_comparison_chart,
)
from history_view import render_history
from strategy_form import render_rule_inputs

st.set_page_config(
    page_title="Investment Strategy Lab",
    layout="wide",
    initial_sidebar_state="expanded",
)

TRADE_COLUMNS = [
    "trade_date",
    "side",
    "stock_name",
    "quantity",
    "price",
    "trade_detail",
]


def _execute_pipeline(payload: dict) -> tuple[dict, dict]:
    prices = get_json(
        f"/api/prices?stock_name={payload['ticker']}"
        f"&start={payload['start_date']}"
        f"&end={payload['end_date']}"
        f"&data_type={payload['data_type']}"
    )
    backtest = post_json("/api/backtest", payload)
    return prices, backtest


def _store_run_results(prices: dict, backtest: dict, payload: dict) -> None:
    st.session_state["prices_payload"] = prices
    st.session_state["backtest_payload"] = backtest
    st.session_state["last_payload"] = payload
    st.session_state["last_error"] = None
    st.session_state["sensitivity_df"] = None


def _initialize_defaults() -> None:
    if "workbench_initialized" not in st.session_state:
        apply_default_state(reference_end=date.today())
        st.session_state["workbench_initialized"] = True
        st.session_state["auto_ran_once"] = False


_initialize_defaults()

# ---------------------------------------------------------------------------
# Sidebar: Ingestion & Capital + Strategy Rules
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Data Solution Controls")
    st.subheader("1. Ingestion & Capital")
    initial_capital = st.number_input(
        "Initial Capital ($)",
        min_value=100.0,
        step=500.0,
        key="initial_capital",
    )

    ticker = st.text_input("Ticker Symbol", key="ticker_input").strip().upper()
    date_c1, date_c2 = st.columns(2)
    with date_c1:
        start_date = st.date_input("Start Date", key="start_date")
    with date_c2:
        end_date = st.date_input("End Date", key="end_date")

    data_type = st.selectbox(
        "Granularity",
        options=["daily", "hourly"],
        key="data_type",
        help="yfinance supports hourly bars for shorter lookback windows (typically <= 730 days).",
    )

    st.divider()
    st.subheader("2. Strategy Rules")
    buy_rule_config = render_rule_inputs(
        "Enable BUY Rule", "BUY", "buy_rule", "buy", start_date, end_date, compact=True
    )
    sell_rule_config = render_rule_inputs(
        "Enable SELL Rule", "SELL", "sell_rule", "sell", start_date, end_date, compact=True
    )

    strategy_configs = [cfg for cfg in (buy_rule_config, sell_rule_config) if cfg is not None]
    if not strategy_configs:
        st.warning("Enable at least one trading rule.")

    run_clicked = st.button("Run Data Pipeline & Backtest", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Trigger Pipeline Execution (Manual Run or First-Visit Auto-Demo)
# ---------------------------------------------------------------------------
should_auto_run = not st.session_state.get("auto_ran_once", False)

if run_clicked or should_auto_run:
    st.session_state["auto_ran_once"] = True
    if not ticker:
        st.session_state["last_error"] = "Ticker symbol is required."
    elif start_date >= end_date:
        st.session_state["last_error"] = "Start Date must be earlier than End Date."
    elif not strategy_configs:
        st.session_state["last_error"] = "Please enable at least one trading rule."
    else:
        payload = {
            "ticker": ticker,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "initial_capital": float(initial_capital),
            "data_type": data_type,
            "strategies": strategy_configs,
        }
        try:
            with st.spinner(f"Running backtest for {ticker}..."):
                prices_resp, backtest_resp = _execute_pipeline(payload)
        except HTTPError as exc:
            error_body = exc.read().decode("utf-8")
            st.session_state["last_error"] = f"Backend error: {error_body}"
        except URLError:
            st.session_state["last_error"] = (
                "FastAPI backend is unreachable. Start it with: `uvicorn app.main:app --reload`"
            )
        else:
            _store_run_results(prices_resp, backtest_resp, payload)

# ---------------------------------------------------------------------------
# Main Canvas: KPI Summary + Dashboard & Signal Audit Tabs
# ---------------------------------------------------------------------------
st.title("Investment Strategy Lab")

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

prices_payload = st.session_state.get("prices_payload")
backtest_payload = st.session_state.get("backtest_payload")
last_payload = st.session_state.get("last_payload")

if not prices_payload or not backtest_payload or not last_payload:
    st.info("Configure a dataset and strategy in the sidebar to run the backtest.")
    st.stop()

price_df = prepare_price_frame(prices_payload["prices"])
summary = backtest_payload["summary"]
trades_df = pd.DataFrame(backtest_payload["trades"])
portfolio_df, port_kpis = build_portfolio_analytics(
    backtest_payload["daily_values"],
    price_df,
    float(summary["initial_capital"]),
)

rule_pills = "  |  ".join(describe_rule(s) for s in last_payload["strategies"])
st.markdown(
    f"**Active Dataset:** `{last_payload['ticker']}` ({last_payload['data_type']}) "
    f"from `{last_payload['start_date']}` to `{last_payload['end_date']}` "
    f"— {len(price_df)} bars  \n"
    f"**Active Rules:** {rule_pills}"
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Initial Capital", f"${summary['initial_capital']:,.0f}")
k2.metric("Final Value", f"${summary['final_value']:,.2f}", delta=f"${summary['total_pnl']:+,.2f}")
k3.metric(
    "Strategy Return",
    f"{summary['total_return']:.2%}",
    delta=f"{port_kpis.get('excess_return', 0.0):+.2%} vs B&H",
)
k4.metric("Buy & Hold Return", f"{port_kpis.get('buy_hold_return', 0.0):.2%}")
k5.metric("Max Drawdown", f"{port_kpis.get('max_drawdown', 0.0):.2%}")
executed_count = (
    int(trades_df["side"].isin(["BUY", "SELL"]).sum()) if not trades_df.empty else 0
)
k6.metric("Executed / Total Signals", f"{executed_count} / {summary['trade_count']}")

tab_dashboard, tab_audit = st.tabs(
    [
        "Strategy & KPI Dashboard",
        "Signal Audit & Compare",
    ]
)

# ---------------------------------------------------------------------------
# Tab 1: Strategy & KPI Dashboard
# ---------------------------------------------------------------------------
with tab_dashboard:
    st.subheader("Interactive Performance & Signal Overlay")

    show_invalid_markers = st.checkbox(
        "Show Blocked (INVALID) Signals on Price Chart",
        value=False,
        help="Displays amber X markers on dates when a rule fired but cash/position constraints blocked execution.",
    )

    chart_left, chart_right = st.columns(2)
    with chart_left:
        st.markdown("**Price, Active Rule Thresholds & Executed Trades (▲ Buy / ▼ Sell)**")
        st.altair_chart(
            price_and_signals_chart(
                price_df,
                trades_df,
                last_payload["strategies"],
                show_invalid=show_invalid_markers,
            ),
            use_container_width=True,
        )

    with chart_right:
        st.markdown("**Strategy Equity Curve vs. Buy-and-Hold Benchmark**")
        st.altair_chart(benchmark_equity_chart(portfolio_df), use_container_width=True)

    sub_left, sub_right = st.columns(2)
    with sub_left:
        st.markdown("**Capital Allocation Over Time (Invested Equity vs. Cash)**")
        st.altair_chart(capital_allocation_chart(portfolio_df), use_container_width=True)

    with sub_right:
        st.markdown("**Portfolio Drawdown (Peak-to-Trough %)**")
        st.altair_chart(drawdown_chart(portfolio_df), use_container_width=True)

    with st.expander("What-If Parameter Sensitivity Sweep (3 Variations)", expanded=False):
        st.caption(
            "Tests 3 parameter variations around your primary rule using the same `/api/backtest` engine "
            "to evaluate parameter stability."
        )
        if st.button("Run 3-Variation Sensitivity Sweep", key="run_sweep_btn"):
            sweep_configs = build_sensitivity_configs(last_payload)
            sweep_rows = []
            try:
                for label, sweep_payload in sweep_configs:
                    res = post_json("/api/backtest", sweep_payload)
                    s = res["summary"]
                    sweep_rows.append(
                        {
                            "variation": label,
                            "final_value": s["final_value"],
                            "total_pnl": s["total_pnl"],
                            "total_return": s["total_return"],
                            "trade_count": s["trade_count"],
                        }
                    )
                st.session_state["sensitivity_df"] = pd.DataFrame(sweep_rows)
            except (HTTPError, URLError) as exc:
                st.error(f"Sensitivity sweep failed: {exc}")

        sweep_df = st.session_state.get("sensitivity_df")
        if isinstance(sweep_df, pd.DataFrame) and not sweep_df.empty:
            s_c1, s_c2 = st.columns([1.2, 1])
            with s_c1:
                st.altair_chart(sensitivity_comparison_chart(sweep_df), use_container_width=True)
            with s_c2:
                fmt_sweep = sweep_df.copy()
                fmt_sweep["final_value"] = fmt_sweep["final_value"].map(lambda v: f"${v:,.2f}")
                fmt_sweep["total_pnl"] = fmt_sweep["total_pnl"].map(lambda v: f"${v:+,.2f}")
                fmt_sweep["total_return"] = fmt_sweep["total_return"].map(lambda v: f"{v:+.2%}")
                st.dataframe(fmt_sweep, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# Tab 2: Signal Audit, Export & Multi-Run Comparison
# ---------------------------------------------------------------------------
with tab_audit:
    st.subheader("Signal Execution Audit & CSV Export")

    if trades_df.empty:
        st.info("No trading signals were triggered in this scenario.")
    else:
        available_sides = sorted(trades_df["side"].unique().tolist())
        selected_sides = st.multiselect(
            "Filter Signals by Execution Status",
            options=available_sides,
            default=available_sides,
        )
        filtered_trades = trades_df[trades_df["side"].isin(selected_sides)].copy()
        visible_cols = [c for c in TRADE_COLUMNS if c in filtered_trades.columns]
        st.dataframe(filtered_trades[visible_cols], use_container_width=True, hide_index=True)

    dl_c1, dl_c2 = st.columns(2)
    with dl_c1:
        st.download_button(
            "Download Daily Valuation CSV",
            data=portfolio_df.to_csv(index=False).encode("utf-8"),
            file_name=f"{last_payload['ticker']}_portfolio_valuation.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with dl_c2:
        trade_csv = trades_df.to_csv(index=False).encode("utf-8") if not trades_df.empty else b""
        st.download_button(
            "Download Signal Audit CSV",
            data=trade_csv,
            file_name=f"{last_payload['ticker']}_trade_audit.csv",
            mime="text/csv",
            disabled=trades_df.empty,
            use_container_width=True,
        )

    st.divider()
    render_history()
