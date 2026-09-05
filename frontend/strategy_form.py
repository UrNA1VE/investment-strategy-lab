from __future__ import annotations

from datetime import date

import streamlit as st


def build_strategy_config(
    name: str,
    condition_type: str,
    trigger_price: float | None,
    trigger_return: float | None,
    comparison: str | None,
    gap: int | None,
    window: int | None,
    action: str,
    sizing_type: str,
    unit: float,
    rule_start_date: date,
    rule_end_date: date,
) -> dict:
    # Convert form inputs into the strategy config expected by StrategyFactory.
    if condition_type == "price":
        condition = {
            "type": "price",
            "trigger_price": trigger_price,
            "comparison": comparison,
        }

    elif condition_type == "moving_avg":
        condition = {
            "type": "moving_avg",
            "window": window,
            "comparison": comparison,
        }
    elif condition_type == "daily_return":
        condition = {
            "type": "daily_return",
            "trigger_return": trigger_return,
            "comparison": comparison,
        }
    else:
        condition = {
            "type": "date_gap",
            "gap": gap,
        }

    return {
        "name": name,
        "condition": condition,
        "action": action,
        "sizing": {
            "type": sizing_type,
            "unit": unit,
        },
        "start_date": rule_start_date.isoformat(),
        "end_date": rule_end_date.isoformat(),
    }


def render_rule_inputs(
    rule_label: str,
    action: str,
    default_name: str,
    key_prefix: str,
    start_date: date,
    end_date: date,
) -> dict | None:
    # Render one trading rule and return a config dictionary when the rule is enabled.
    is_enabled = st.checkbox(rule_label, value=action == "BUY", key=f"{key_prefix}_enabled")
    if not is_enabled:
        return None

    strategy_name = st.text_input("Rule Name", value=default_name, key=f"{key_prefix}_name")

    condition_col, sizing_col, date_col = st.columns(3)
    with condition_col:
        condition_type = st.selectbox(
            "Condition",
            options=["price", "date_gap", "moving_avg", "daily_return"],
            key=f"{key_prefix}_condition_type",
        )
        if condition_type == "price":
            trigger_price = st.number_input(
                "Trigger Price",
                min_value=0.01,
                value=100.0,
                key=f"{key_prefix}_trigger_price",
            )
            comparison = st.selectbox(
                "Comparison",
                options=["below_or_equal", "above_or_equal"],
                index=0 if action == "BUY" else 1,
                key=f"{key_prefix}_comparison",
            )
            gap = None
            window = None
            trigger_return = None
        elif condition_type == "moving_avg":
            window = st.number_input(
                "Moving Average Window",
                min_value=1,
                value=20,
                step=1,
                key=f"{key_prefix}_window",
            )
            comparison = st.selectbox(
                "Comparison",
                options=["below_or_equal", "above_or_equal"],
                index=0 if action == "BUY" else 1,
                key=f"{key_prefix}_ma_comparison",
            )
            trigger_price = None
            trigger_return = None
            gap = None
        elif condition_type == "daily_return":
            trigger_return_percent = st.number_input(
                "Trigger Daily Return (%)",
                min_value=-99.0,
                max_value=100.0,
                value=-3.0 if action == "BUY" else 5.0,
                step=0.5,
                key=f"{key_prefix}_trigger_return",
            )
            comparison = st.selectbox(
                "Comparison",
                options=["below_or_equal", "above_or_equal"],
                index=0 if action == "BUY" else 1,
                key=f"{key_prefix}_return_comparison",
            )
            trigger_return = trigger_return_percent / 100
            trigger_price = None
            gap = None
            window = None
        else:
            gap = st.number_input("Gap Days", min_value=1, value=5, step=1, key=f"{key_prefix}_gap")
            trigger_price = None
            trigger_return = None
            comparison = None
            window = None

    with sizing_col:
        if action == "BUY":
            sizing_type = st.selectbox(
                "Sizing",
                options=["fixed_shares", "cash_percent"],
                key=f"{key_prefix}_sizing_type",
            )
        else:
            sizing_type = st.selectbox(
                "Sizing",
                options=["fixed_shares", "position_percent"],
                key=f"{key_prefix}_sizing_type",
            )

        if sizing_type == "fixed_shares":
            unit = st.number_input("Unit", min_value=1, value=1, step=1, key=f"{key_prefix}_unit")
        else:
            unit = st.number_input(
                "Unit",
                min_value=0.01,
                max_value=1.0,
                value=0.5,
                key=f"{key_prefix}_unit",
            )

    with date_col:
        rule_start_date = st.date_input("Rule Start Date", value=start_date, key=f"{key_prefix}_start")
        rule_end_date = st.date_input("Rule End Date", value=end_date, key=f"{key_prefix}_end")

    return build_strategy_config(
        name=strategy_name,
        condition_type=condition_type,
        trigger_price=trigger_price,
        trigger_return=trigger_return,
        comparison=comparison,
        gap=int(gap) if gap is not None else None,
        window=int(window) if window is not None else None,
        action=action,
        sizing_type=sizing_type,
        unit=unit,
        rule_start_date=rule_start_date,
        rule_end_date=rule_end_date,
    )
