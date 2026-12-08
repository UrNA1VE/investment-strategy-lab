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


def _ensure_default(key: str, value) -> None:
    if key not in st.session_state:
        st.session_state[key] = value


def render_rule_inputs(
    rule_label: str,
    action: str,
    default_name: str,
    key_prefix: str,
    start_date: date,
    end_date: date,
    compact: bool = True,
) -> dict | None:
    """Render one trading rule and return a config dict when enabled."""
    _ensure_default(f"{key_prefix}_enabled", action == "BUY")
    is_enabled = st.checkbox(rule_label, key=f"{key_prefix}_enabled")
    if not is_enabled:
        return None

    _ensure_default(f"{key_prefix}_name", default_name)
    _ensure_default(f"{key_prefix}_condition_type", "moving_avg")
    _ensure_default(f"{key_prefix}_trigger_price", 150.0)
    _ensure_default(f"{key_prefix}_comparison", "below_or_equal" if action == "BUY" else "above_or_equal")
    _ensure_default(f"{key_prefix}_window", 20)
    _ensure_default(f"{key_prefix}_ma_comparison", "below_or_equal" if action == "BUY" else "above_or_equal")
    _ensure_default(f"{key_prefix}_trigger_return", -2.5 if action == "BUY" else 3.0)
    _ensure_default(f"{key_prefix}_return_comparison", "below_or_equal" if action == "BUY" else "above_or_equal")
    _ensure_default(f"{key_prefix}_gap", 5)
    default_sizing = "cash_percent" if action == "BUY" else "position_percent"
    _ensure_default(f"{key_prefix}_sizing_type", default_sizing)
    _ensure_default(f"{key_prefix}_unit", 0.5)
    _ensure_default(f"{key_prefix}_start", start_date)
    _ensure_default(f"{key_prefix}_end", end_date)

    container = st.expander(f"{action} Rule Settings", expanded=False) if compact else st.container()
    with container:
        strategy_name = st.text_input("Rule Name", key=f"{key_prefix}_name")

        condition_type = st.selectbox(
            "Condition",
            options=["moving_avg", "daily_return", "price", "date_gap"],
            key=f"{key_prefix}_condition_type",
        )

        trigger_price: float | None = None
        trigger_return: float | None = None
        comparison: str | None = None
        gap: int | None = None
        window: int | None = None

        if condition_type == "price":
            p_c1, p_c2 = st.columns(2)
            with p_c1:
                trigger_price = st.number_input(
                    "Trigger Price ($)",
                    min_value=0.01,
                    step=5.0,
                    key=f"{key_prefix}_trigger_price",
                )
            with p_c2:
                comparison = st.selectbox(
                    "Comparison",
                    options=["below_or_equal", "above_or_equal"],
                    key=f"{key_prefix}_comparison",
                )
        elif condition_type == "moving_avg":
            m_c1, m_c2 = st.columns(2)
            with m_c1:
                window = st.number_input(
                    "MA Window",
                    min_value=1,
                    max_value=250,
                    step=1,
                    key=f"{key_prefix}_window",
                )
            with m_c2:
                comparison = st.selectbox(
                    "Comparison",
                    options=["below_or_equal", "above_or_equal"],
                    key=f"{key_prefix}_ma_comparison",
                )
        elif condition_type == "daily_return":
            r_c1, r_c2 = st.columns(2)
            with r_c1:
                trigger_return_percent = st.number_input(
                    "Daily Return (%)",
                    min_value=-99.0,
                    max_value=100.0,
                    step=0.5,
                    key=f"{key_prefix}_trigger_return",
                )
            with r_c2:
                comparison = st.selectbox(
                    "Comparison",
                    options=["below_or_equal", "above_or_equal"],
                    key=f"{key_prefix}_return_comparison",
                )
            trigger_return = trigger_return_percent / 100.0
        else:
            gap = st.number_input("Gap Days", min_value=1, step=1, key=f"{key_prefix}_gap")

        sizing_options = ["cash_percent", "fixed_shares"] if action == "BUY" else ["position_percent", "fixed_shares"]
        if st.session_state[f"{key_prefix}_sizing_type"] not in sizing_options:
            st.session_state[f"{key_prefix}_sizing_type"] = sizing_options[0]

        s_c1, s_c2 = st.columns(2)
        with s_c1:
            sizing_type = st.selectbox(
                "Sizing",
                options=sizing_options,
                key=f"{key_prefix}_sizing_type",
            )
        with s_c2:
            if sizing_type == "fixed_shares":
                if not isinstance(st.session_state[f"{key_prefix}_unit"], int) or st.session_state[f"{key_prefix}_unit"] < 1:
                    st.session_state[f"{key_prefix}_unit"] = 1
                unit = st.number_input("Shares", min_value=1, step=1, key=f"{key_prefix}_unit")
            else:
                if float(st.session_state[f"{key_prefix}_unit"]) > 1.0 or float(st.session_state[f"{key_prefix}_unit"]) < 0.01:
                    st.session_state[f"{key_prefix}_unit"] = 0.5
                unit = st.number_input(
                    "Fraction",
                    min_value=0.01,
                    max_value=1.0,
                    step=0.05,
                    key=f"{key_prefix}_unit",
                )

        date_col_1, date_col_2 = st.columns(2)
        with date_col_1:
            rule_start_date = st.date_input("Rule Start", key=f"{key_prefix}_start")
        with date_col_2:
            rule_end_date = st.date_input("Rule End", key=f"{key_prefix}_end")

    return build_strategy_config(
        name=strategy_name or default_name,
        condition_type=condition_type,
        trigger_price=trigger_price,
        trigger_return=trigger_return,
        comparison=comparison,
        gap=int(gap) if gap is not None else None,
        window=int(window) if window is not None else None,
        action=action,
        sizing_type=sizing_type,
        unit=float(unit),
        rule_start_date=rule_start_date,
        rule_end_date=rule_end_date,
    )
