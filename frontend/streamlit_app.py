from __future__ import annotations

from datetime import date, timedelta
from urllib.error import HTTPError, URLError

import pandas as pd
import streamlit as st

from analytics import (
    add_rolling_features,
    build_portfolio_analytics,
    build_sensitivity_configs,
    build_validation_checks,
    compute_eda_metrics,
    prepare_price_frame,
)
from api_client import get_json, post_json
from charts import (
    benchmark_equity_chart,
    capital_allocation_chart,
    drawdown_chart,
    price_and_signals_chart,
    price_outlier_chart,
    return_distribution_chart,
    rolling_band_chart,
    rolling_volatility_volume_chart,
    sensitivity_comparison_chart,
)
from history_view import render_history
from presets import PRESETS, apply_preset_to_state, describe_rule
from strategy_form import render_rule_inputs

st.set_page_config(
    page_title="Investment Strategy Lab | End-to-End Data Solution Workbench",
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
        apply_preset_to_state("ma_reversion", reference_end=date.today())
        st.session_state["workbench_initialized"] = True
        st.session_state["auto_ran_once"] = False


_initialize_defaults()

# ---------------------------------------------------------------------------
# Sidebar: Presets, Ingestion Scope, Decision Rules & Execution
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Data Solution Controls")
    st.caption("1-Click Presets (Recommended for Demo)")

    preset_cols = st.columns(len(PRESETS))
    for idx, (preset_key, preset_cfg) in enumerate(PRESETS.items()):
        with preset_cols[idx]:
            if st.button(
                preset_cfg["label"].split(" (")[0],
                help=preset_cfg["description"],
                use_container_width=True,
                key=f"preset_btn_{preset_key}",
            ):
                apply_preset_to_state(preset_key, reference_end=date.today())
                st.session_state["trigger_preset_run"] = True
                st.rerun()

    active_key = st.session_state.get("active_preset")
    if active_key in PRESETS:
        st.info(f"**Preset:** {PRESETS[active_key]['description']}")

    st.divider()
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

    if strategy_configs:
        st.caption("Live Rule Specification")
        for cfg in strategy_configs:
            st.markdown(f"- {describe_rule(cfg)}")
    else:
        st.warning("Enable at least one trading rule.")

    run_clicked = st.button("Run Data Pipeline & Backtest", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Trigger Pipeline Execution (Manual Run, Preset Click, or First-Visit Auto-Demo)
# ---------------------------------------------------------------------------
should_auto_run = not st.session_state.get("auto_ran_once", False)
should_preset_run = st.session_state.pop("trigger_preset_run", False)

if run_clicked or should_preset_run or should_auto_run:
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
            with st.spinner(f"Running ETL, validation, and backtest for {ticker}..."):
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
# Main Workbench Canvas
# ---------------------------------------------------------------------------
st.title("Investment Strategy Lab")
st.caption(
    "End-to-End Interactive Data Solution Workbench — Ingestion, ETL Validation, Statistical EDA, "
    "Rule Modeling, and KPI Diagnostics"
)

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

prices_payload = st.session_state.get("prices_payload")
backtest_payload = st.session_state.get("backtest_payload")
last_payload = st.session_state.get("last_payload")

if not prices_payload or not backtest_payload or not last_payload:
    st.info(
        "Configure a dataset and strategy in the sidebar (or click a 1-click preset) to run the data pipeline."
    )
    st.stop()

price_df = prepare_price_frame(prices_payload["prices"])
quality_report = prices_payload.get("quality_report")
summary = backtest_payload["summary"]
trades_df = pd.DataFrame(backtest_payload["trades"])
portfolio_df, port_kpis = build_portfolio_analytics(
    backtest_payload["daily_values"],
    price_df,
    float(summary["initial_capital"]),
)

# Active Scenario Banner
rule_pills = "  |  ".join(describe_rule(s) for s in last_payload["strategies"])
st.markdown(
    f"**Active Dataset:** `{last_payload['ticker']}` ({last_payload['data_type']}) "
    f"from `{last_payload['start_date']}` to `{last_payload['end_date']}` "
    f"— {len(price_df)} validated bars  \n"
    f"**Active Rules:** {rule_pills}"
)

# Top KPI Summary Strip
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

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "1. Ingestion & Data Quality",
        "2. Statistical EDA",
        "3. Strategy & KPI Dashboard",
        "4. Signal Audit & Compare",
        "5. Solution Architecture",
    ]
)

# ---------------------------------------------------------------------------
# Tab 1: Ingestion & ETL Validation Controls
# ---------------------------------------------------------------------------
with tab1:
    st.subheader("ETL Pipeline & Data Quality Gate")
    st.caption(
        "Surfaces raw ingestion counts, cleaning transformations, automated schema/OHLC validation checks, "
        "and interactive outlier inspection."
    )

    qr = quality_report or {}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Raw Rows Extracted", qr.get("raw_row_count", len(price_df)))
    c2.metric("Duplicates Removed", qr.get("duplicates_removed", 0))
    c3.metric("Null Rows Dropped", qr.get("missing_values_dropped", 0))
    c4.metric("Clean Validated Rows", qr.get("cleaned_row_count", len(price_df)))

    outlier_threshold_pct = st.slider(
        "Outlier Return Threshold (|Daily Return| >= X%)",
        min_value=1.0,
        max_value=15.0,
        value=3.0,
        step=0.5,
    )

    checks_df, outliers_df = build_validation_checks(price_df, quality_report, outlier_threshold_pct)

    val_col, chart_col = st.columns([1.1, 1.3])
    with val_col:
        st.markdown("**Automated Validation Controls**")
        st.dataframe(checks_df, use_container_width=True, hide_index=True)

    with chart_col:
        st.markdown(f"**Close Price & Flagged Return Outliers (|ret| >= {outlier_threshold_pct:.1f}%)**")
        st.altair_chart(price_outlier_chart(price_df, outlier_threshold_pct), use_container_width=True)

    with st.expander(f"Flagged Outlier Sessions ({len(outliers_df)})", expanded=False):
        if outliers_df.empty:
            st.info(f"No sessions exceeded ±{outlier_threshold_pct:.1f}% daily return.")
        else:
            out_view = outliers_df[["date", "open", "high", "low", "close", "daily_return", "volume"]].copy()
            out_view["date"] = out_view["date"].dt.date
            out_view["daily_return"] = out_view["daily_return"].map(lambda v: f"{v:+.2%}")
            st.dataframe(out_view, use_container_width=True, hide_index=True)

    with st.expander("Validated Dataset Preview & Summary Statistics", expanded=False):
        preview_df = price_df[["date", "open", "high", "low", "close", "adjusted_close", "volume"]].copy()
        preview_df["date"] = preview_df["date"].dt.date
        st.dataframe(preview_df.tail(25), use_container_width=True, hide_index=True)
        st.markdown("**Numeric Summary (`describe()`)**")
        st.dataframe(
            price_df[["open", "high", "low", "close", "volume", "daily_return"]].describe().round(4),
            use_container_width=True,
        )

# ---------------------------------------------------------------------------
# Tab 2: Exploratory Data Analysis & Statistical Profiling
# ---------------------------------------------------------------------------
with tab2:
    st.subheader("Exploratory Data Analysis & Statistical Profiling")
    eda = compute_eda_metrics(price_df)

    e1, e2, e3, e4, e5 = st.columns(5)
    e1.metric("Mean Daily Return", f"{eda['mean_return']:.3%}")
    e2.metric("Annualized Volatility", f"{eda['ann_volatility']:.2%}")
    e3.metric("Return Skewness", f"{eda['skewness']:.2f}")
    e4.metric("5% Empirical VaR", f"{eda['var_5']:.2%}")
    e5.metric("Price Range", f"${eda['min_close']:,.2f} – ${eda['max_close']:,.2f}")

    dist_col, roll_col = st.columns([1.0, 1.3])
    with dist_col:
        st.markdown("**Daily Return Distribution vs. Mean & 5% VaR**")
        st.altair_chart(
            return_distribution_chart(price_df, eda["mean_return"], eda["var_5"]),
            use_container_width=True,
        )

    with roll_col:
        rolling_window = st.slider(
            "Interactive Rolling Feature Window (Trading Bars)",
            min_value=5,
            max_value=60,
            value=20,
            step=1,
        )
        rolling_df = add_rolling_features(price_df, rolling_window)
        st.markdown(f"**Price with SMA({rolling_window}) & ±1σ Volatility Band**")
        st.altair_chart(rolling_band_chart(rolling_df, rolling_window), use_container_width=True)

    st.markdown(f"**Rolling {rolling_window}-Day Annualized Volatility Profile**")
    st.altair_chart(rolling_volatility_volume_chart(rolling_df, rolling_window), use_container_width=True)

# ---------------------------------------------------------------------------
# Tab 3: Strategy & KPI Dashboard
# ---------------------------------------------------------------------------
with tab3:
    st.subheader("Interactive Performance & Signal Overlay")

    opt_col1, opt_col2 = st.columns([1, 3])
    with opt_col1:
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

    # Parameter Sensitivity Sweep ("What-If" Analysis)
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
# Tab 4: Signal Audit, Export & Multi-Run Comparison
# ---------------------------------------------------------------------------
with tab4:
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

# ---------------------------------------------------------------------------
# Tab 5: End-to-End Solution Architecture
# ---------------------------------------------------------------------------
with tab5:
    st.subheader("End-to-End Data Solution Architecture")
    st.markdown(
        """
This workbench demonstrates every stage of an operational analytics pipeline, built with **FastAPI**, **pandas**, **Altair**, **Streamlit**, **Docker**, and **Azure Container Apps**:

1. **Data Ingestion (`/api/prices`)**: Pulls public OHLCV time-series market bars (`daily` / `hourly`) via `MarketDataService` and `StockFactory`.
2. **ETL & Quality Gate (`Stock._clean_data`)**: Standardizes schemas, deduplicates timestamps, enforces monotonic ordering, drops incomplete bars, validates OHLC bounds, and emits a structured `DataQualityReport`.
3. **Statistical EDA**: Computes empirical return distributions, annualized volatility, skewness, 5% Value-at-Risk, and interactive rolling volatility bands.
4. **Configurable Scenario Modeling (`/api/backtest`)**: Evaluates modular rule conditions (`moving_avg`, `daily_return`, `price`, `date_gap`) and position sizing (`cash_percent`, `position_percent`, `fixed_shares`) through the `Portfolio` simulation engine.
5. **KPI Reporting, Signal Audit & Experiment Tracking (`/api/history`)**: Overlays execution markers, benchmarks against Buy-and-Hold, audits `INVALID` signals, exports CSV datasets, and persists runs for multi-scenario comparison.
"""
    )
