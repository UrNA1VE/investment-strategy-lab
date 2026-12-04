from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

PRESETS: dict[str, dict] = {
    "ma_reversion": {
        "label": "MA Trend (AAPL)",
        "description": "Buy when AAPL dips to/below 20-day MA; trim when it recovers above.",
        "ticker": "AAPL",
        "lookback_days": 180,
        "initial_capital": 10000.0,
        "data_type": "daily",
        "buy": {
            "enabled": True,
            "name": "buy_below_ma20",
            "condition_type": "moving_avg",
            "window": 20,
            "comparison": "below_or_equal",
            "trigger_price": 200.0,
            "trigger_return_pct": -2.5,
            "gap": 5,
            "sizing_type": "cash_percent",
            "unit": 0.5,
        },
        "sell": {
            "enabled": True,
            "name": "sell_above_ma20",
            "condition_type": "moving_avg",
            "window": 20,
            "comparison": "above_or_equal",
            "trigger_price": 220.0,
            "trigger_return_pct": 3.0,
            "gap": 10,
            "sizing_type": "position_percent",
            "unit": 0.5,
        },
    },
    "dip_buyer": {
        "label": "Dip Buyer (NVDA)",
        "description": "Buy 40% cash on -2.5% daily drops; take profit on +3.0% rallies.",
        "ticker": "NVDA",
        "lookback_days": 180,
        "initial_capital": 10000.0,
        "data_type": "daily",
        "buy": {
            "enabled": True,
            "name": "buy_daily_dip",
            "condition_type": "daily_return",
            "window": 20,
            "comparison": "below_or_equal",
            "trigger_price": 120.0,
            "trigger_return_pct": -2.5,
            "gap": 5,
            "sizing_type": "cash_percent",
            "unit": 0.4,
        },
        "sell": {
            "enabled": True,
            "name": "take_profit_rally",
            "condition_type": "daily_return",
            "window": 20,
            "comparison": "above_or_equal",
            "trigger_price": 140.0,
            "trigger_return_pct": 3.0,
            "gap": 10,
            "sizing_type": "position_percent",
            "unit": 0.5,
        },
    },
    "systematic_dca": {
        "label": "DCA Schedule (SPY)",
        "description": "Invest 20% of remaining cash into SPY every 5 trading days.",
        "ticker": "SPY",
        "lookback_days": 180,
        "initial_capital": 10000.0,
        "data_type": "daily",
        "buy": {
            "enabled": True,
            "name": "dca_every_5_days",
            "condition_type": "date_gap",
            "window": 20,
            "comparison": "below_or_equal",
            "trigger_price": 500.0,
            "trigger_return_pct": -2.0,
            "gap": 5,
            "sizing_type": "cash_percent",
            "unit": 0.2,
        },
        "sell": {
            "enabled": False,
            "name": "sell_rule",
            "condition_type": "moving_avg",
            "window": 20,
            "comparison": "above_or_equal",
            "trigger_price": 550.0,
            "trigger_return_pct": 5.0,
            "gap": 10,
            "sizing_type": "position_percent",
            "unit": 0.5,
        },
    },
}


def apply_preset_to_state(preset_key: str, reference_end: date | None = None) -> None:
    preset = PRESETS[preset_key]
    end_d = reference_end or date.today()
    start_d = end_d - timedelta(days=preset["lookback_days"])

    st.session_state["active_preset"] = preset_key
    st.session_state["initial_capital"] = float(preset["initial_capital"])
    st.session_state["ticker_input"] = preset["ticker"]
    st.session_state["start_date"] = start_d
    st.session_state["end_date"] = end_d
    st.session_state["data_type"] = preset["data_type"]

    for side in ("buy", "sell"):
        cfg = preset[side]
        st.session_state[f"{side}_enabled"] = cfg["enabled"]
        st.session_state[f"{side}_name"] = cfg["name"]
        st.session_state[f"{side}_condition_type"] = cfg["condition_type"]
        st.session_state[f"{side}_window"] = int(cfg["window"])
        st.session_state[f"{side}_comparison"] = cfg["comparison"]
        st.session_state[f"{side}_ma_comparison"] = cfg["comparison"]
        st.session_state[f"{side}_return_comparison"] = cfg["comparison"]
        st.session_state[f"{side}_trigger_price"] = float(cfg["trigger_price"])
        st.session_state[f"{side}_trigger_return"] = float(cfg["trigger_return_pct"])
        st.session_state[f"{side}_gap"] = int(cfg["gap"])
        st.session_state[f"{side}_sizing_type"] = cfg["sizing_type"]
        st.session_state[f"{side}_unit"] = (
            int(cfg["unit"]) if cfg["sizing_type"] == "fixed_shares" else float(cfg["unit"])
        )
        st.session_state[f"{side}_start"] = start_d
        st.session_state[f"{side}_end"] = end_d


def describe_rule(strategy_config: dict) -> str:
    action = strategy_config["action"]
    cond = strategy_config["condition"]
    sizing = strategy_config["sizing"]

    cond_type = cond["type"]
    if cond_type == "price":
        op = "<=" if cond.get("comparison") == "below_or_equal" else ">="
        cond_text = f"close {op} ${cond['trigger_price']:,.2f}"
    elif cond_type == "moving_avg":
        op = "<=" if cond.get("comparison") == "below_or_equal" else ">="
        cond_text = f"close {op} {cond['window']}-day MA"
    elif cond_type == "daily_return":
        op = "<=" if cond.get("comparison") == "below_or_equal" else ">="
        pct = (cond.get("trigger_return") or 0.0) * 100
        cond_text = f"daily return {op} {pct:+.1f}%"
    else:
        cond_text = f"every {cond['gap']} trading days"

    sizing_type = sizing["type"]
    unit = sizing["unit"]
    if sizing_type == "fixed_shares":
        sizing_text = f"{int(unit)} share(s)"
    elif sizing_type == "cash_percent":
        sizing_text = f"{unit * 100:.0f}% of available cash"
    else:
        sizing_text = f"{unit * 100:.0f}% of open position"

    return f"**{action}** {sizing_text} when {cond_text}"
