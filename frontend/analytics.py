from __future__ import annotations

import copy
from datetime import date, timedelta
from math import sqrt

import numpy as np
import pandas as pd
import streamlit as st


def apply_default_state(reference_end: date | None = None) -> None:
    end_d = reference_end or date.today()
    start_d = end_d - timedelta(days=180)

    st.session_state["initial_capital"] = 10000.0
    st.session_state["ticker_input"] = "AAPL"
    st.session_state["start_date"] = start_d
    st.session_state["end_date"] = end_d
    st.session_state["data_type"] = "daily"

    defaults = {
        "buy": {
            "enabled": True,
            "name": "buy_below_ma20",
            "condition_type": "moving_avg",
            "window": 20,
            "comparison": "below_or_equal",
            "trigger_price": 200.0,
            "trigger_return": -2.5,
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
            "trigger_return": 3.0,
            "gap": 10,
            "sizing_type": "position_percent",
            "unit": 0.5,
        },
    }

    for side, cfg in defaults.items():
        st.session_state[f"{side}_enabled"] = cfg["enabled"]
        st.session_state[f"{side}_name"] = cfg["name"]
        st.session_state[f"{side}_condition_type"] = cfg["condition_type"]
        st.session_state[f"{side}_window"] = cfg["window"]
        st.session_state[f"{side}_comparison"] = cfg["comparison"]
        st.session_state[f"{side}_ma_comparison"] = cfg["comparison"]
        st.session_state[f"{side}_return_comparison"] = cfg["comparison"]
        st.session_state[f"{side}_trigger_price"] = cfg["trigger_price"]
        st.session_state[f"{side}_trigger_return"] = cfg["trigger_return"]
        st.session_state[f"{side}_gap"] = cfg["gap"]
        st.session_state[f"{side}_sizing_type"] = cfg["sizing_type"]
        st.session_state[f"{side}_unit"] = cfg["unit"]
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


def prepare_price_frame(prices: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(prices)
    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    df["daily_return"] = df["close"].pct_change()
    return df


def build_portfolio_analytics(
    daily_values: list[dict],
    price_df: pd.DataFrame,
    initial_capital: float,
) -> tuple[pd.DataFrame, dict]:
    port_df = pd.DataFrame(daily_values)
    if port_df.empty:
        return port_df, {}

    port_df["date"] = pd.to_datetime(port_df["date"])
    port_df = port_df.sort_values("date").reset_index(drop=True)

    merged = port_df.merge(price_df[["date", "close"]], on="date", how="left")
    first_close = merged["close"].dropna().iloc[0] if not merged["close"].dropna().empty else None

    if first_close and first_close > 0:
        merged["buy_hold_value"] = initial_capital * (merged["close"] / first_close)
    else:
        merged["buy_hold_value"] = initial_capital

    merged["strategy_return"] = merged["total_value"] / initial_capital - 1.0
    merged["buy_hold_return"] = merged["buy_hold_value"] / initial_capital - 1.0

    running_peak = merged["total_value"].cummax()
    merged["drawdown"] = (merged["total_value"] - running_peak) / running_peak.replace(0, np.nan)
    merged["daily_port_return"] = merged["total_value"].pct_change().fillna(0.0)

    max_drawdown = float(merged["drawdown"].min()) if not merged["drawdown"].isna().all() else 0.0
    buy_hold_final_ret = float(merged["buy_hold_return"].iloc[-1])
    strategy_final_ret = float(merged["strategy_return"].iloc[-1])

    std_ret = float(merged["daily_port_return"].std(ddof=1)) if len(merged) > 1 else 0.0
    sharpe = (
        float(merged["daily_port_return"].mean() / std_ret * sqrt(252))
        if std_ret > 0
        else 0.0
    )

    kpis = {
        "max_drawdown": max_drawdown,
        "buy_hold_return": buy_hold_final_ret,
        "excess_return": strategy_final_ret - buy_hold_final_ret,
        "sharpe_approx": sharpe,
    }
    return merged, kpis


def build_sensitivity_configs(base_payload: dict) -> list[tuple[str, dict]]:
    strategies = base_payload.get("strategies", [])
    if not strategies:
        return []

    target_idx = 0
    for idx, strat in enumerate(strategies):
        if strat.get("action") == "BUY":
            target_idx = idx
            break

    cond = strategies[target_idx]["condition"]
    cond_type = cond["type"]
    variations: list[tuple[str, dict]] = []

    if cond_type == "moving_avg":
        base_w = int(cond.get("window") or 20)
        candidates = sorted({max(3, base_w - 10), base_w, base_w + 10})
        for w in candidates:
            payload_copy = copy.deepcopy(base_payload)
            payload_copy["strategies"][target_idx]["condition"]["window"] = w
            tag = f"MA({w})" + (" [Current]" if w == base_w else "")
            variations.append((tag, payload_copy))
    elif cond_type == "daily_return":
        base_r = float(cond.get("trigger_return") or -0.02)
        candidates = [round(base_r - 0.015, 4), round(base_r, 4), round(base_r + 0.015, 4)]
        for r in candidates:
            payload_copy = copy.deepcopy(base_payload)
            payload_copy["strategies"][target_idx]["condition"]["trigger_return"] = r
            tag = f"Ret {r * 100:+.1f}%" + (" [Current]" if r == round(base_r, 4) else "")
            variations.append((tag, payload_copy))
    elif cond_type == "date_gap":
        base_g = int(cond.get("gap") or 5)
        candidates = sorted({max(1, base_g - 2), base_g, base_g + 5})
        for g in candidates:
            payload_copy = copy.deepcopy(base_payload)
            payload_copy["strategies"][target_idx]["condition"]["gap"] = g
            tag = f"Every {g}d" + (" [Current]" if g == base_g else "")
            variations.append((tag, payload_copy))
    else:
        base_p = float(cond.get("trigger_price") or 100.0)
        for mult in (0.95, 1.0, 1.05):
            p = round(base_p * mult, 2)
            payload_copy = copy.deepcopy(base_payload)
            payload_copy["strategies"][target_idx]["condition"]["trigger_price"] = p
            tag = f"Price ${p:,.2f}" + (" [Current]" if mult == 1.0 else "")
            variations.append((tag, payload_copy))

    return variations
