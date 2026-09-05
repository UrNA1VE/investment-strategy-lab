from __future__ import annotations

from datetime import date, timedelta
from urllib.error import HTTPError, URLError

import pandas as pd
import streamlit as st

from api_client import get_json, post_json
from history_view import render_history
from strategy_form import render_rule_inputs

trade_columns = [
    "trade_date",
    "side",
    "stock_name",
    "quantity",
    "price"]


st.set_page_config(page_title="Investment Strategy Lab", layout="wide")

title_col, history_col = st.columns([4, 1])
with title_col:
    st.title("Investment Strategy Lab")
with history_col:
    st.write("")
    history_clicked = st.button("History", use_container_width=True)

if history_clicked:
    st.session_state["show_history"] = not st.session_state.get("show_history", False)

if st.session_state.get("show_history", False):
    render_history()

st.subheader("1. Initial Capital")
initial_capital = st.number_input(
    "Initial Capital",
    min_value=100.0,
    value=10000.0,
    step=500.0,
)

st.subheader("2. Stock")
stock_col, date_col_1, date_col_2 = st.columns(3)
with stock_col:
    ticker = st.text_input("Ticker", value="AAPL").strip().upper()
with date_col_1:
    start_date = st.date_input("Start Date", value=date.today() - timedelta(days=90))
with date_col_2:
    end_date = st.date_input("End Date", value=date.today())

st.subheader("3. Trading Rules")
buy_rule_config = render_rule_inputs("Add Buy Rule", "BUY", "buy_rule", "buy", start_date, end_date)
sell_rule_config = render_rule_inputs("Add Sell Rule", "SELL", "sell_rule", "sell", start_date, end_date)

run_clicked = st.button("Run Backtest", type="primary")

if run_clicked:
    if not ticker:
        st.error("Ticker is required.")
    elif start_date >= end_date:
        st.error("Start Date must be before End Date.")
    else:
        strategy_configs = [
            strategy_config
            for strategy_config in [buy_rule_config, sell_rule_config]
            if strategy_config is not None
        ]

        if not strategy_configs:
            st.error("Please add at least one trading rule.")
            st.stop()

        payload = {
            "ticker": ticker,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "initial_capital": initial_capital,
            "data_type": "daily",
            "strategies": strategy_configs,
        }

        try:
            prices = get_json(
                f"/api/prices?stock_name={ticker}&start={start_date.isoformat()}&end={end_date.isoformat()}&data_type=daily"
            )
            result = post_json("/api/backtest", payload)
        except HTTPError as exc:
            error_body = exc.read().decode("utf-8")
            st.error(f"Backend returned an error: {error_body}")
        except URLError:
            st.error("FastAPI backend is not running. Start it with: uvicorn app.main:app --reload")
        else:
            price_df = pd.DataFrame(prices["prices"])
            daily_value_df = pd.DataFrame(result["daily_values"])

            chart_col_1, chart_col_2 = st.columns(2)
            with chart_col_1:
                st.subheader("Stock Price")
                st.line_chart(price_df, x="date", y="close")

            with chart_col_2:
                st.subheader("Portfolio Value")
                st.line_chart(daily_value_df, x="date", y="total_value")

            
            summary = result["summary"]

            metric_col_1, metric_col_2, metric_col_3, metric_col_4 = st.columns(4)

            with metric_col_1:
                st.metric("Initial Capital", f'${summary["initial_capital"]:,.2f}')

            with metric_col_2:
                st.metric("Final Value", f'${summary["final_value"]:,.2f}')

            with metric_col_3:
                st.metric("Total Return", f'{summary["total_return"]:.2%}')

            with metric_col_4:
                st.metric("PnL", f'${summary["total_pnl"]:,.2f}')
                        
            trade_df = pd.DataFrame(result["trades"])
            if not trade_df.empty:
                visible_columns = [column for column in trade_columns if column in trade_df.columns]

                with st.expander("Trade History", expanded=False):
                    st.dataframe(trade_df[visible_columns], use_container_width=True)
            else:
                st.info("No trades were generated for this backtest.")

st.caption("More features are still under development.")
