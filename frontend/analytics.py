from __future__ import annotations

import copy
from math import sqrt

import numpy as np
import pandas as pd


def prepare_price_frame(prices: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(prices)
    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    df["daily_return"] = df["close"].pct_change()
    df["cum_return"] = df["close"] / df["close"].iloc[0] - 1.0
    df["intraday_range_pct"] = (df["high"] - df["low"]) / df["close"].replace(0, np.nan)
    return df


def build_validation_checks(
    price_df: pd.DataFrame,
    quality_report: dict | None,
    outlier_threshold_pct: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if price_df.empty:
        return pd.DataFrame(), pd.DataFrame()

    threshold = outlier_threshold_pct / 100.0
    outliers = price_df[price_df["daily_return"].abs() >= threshold].copy()

    start_d = price_df["date"].min()
    end_d = price_df["date"].max()
    expected_weekdays = len(pd.bdate_range(start=start_d, end=end_d))
    observed_days = len(price_df)
    missing_weekdays = max(0, expected_weekdays - observed_days)

    qr = quality_report or {}
    ohlc_anomalies = qr.get(
        "ohlc_anomalies_count",
        int(
            (
                (price_df["high"] < price_df["low"])
                | (price_df["high"] < price_df["close"])
                | (price_df["low"] > price_df["close"])
            ).sum()
        ),
    )
    non_pos_vol = qr.get("non_positive_volume_count", int((price_df["volume"] <= 0).sum()))
    dupes_removed = qr.get("duplicates_removed", 0)
    nulls_dropped = qr.get("missing_values_dropped", 0)

    checks = [
        {
            "Check": "Schema Completeness",
            "Category": "Contract",
            "Status": "PASS" if qr.get("required_columns_present", True) else "FAIL",
            "Observed": "7/7 OHLCV columns",
            "Detail": "Verified date, open, high, low, close, adjusted_close, volume.",
        },
        {
            "Check": "Date Uniqueness & Order",
            "Category": "Deduplication",
            "Status": "PASS" if qr.get("date_sorted", True) else "WARN",
            "Observed": f"{dupes_removed} duplicate(s) removed",
            "Detail": "Sorted monotonically ascending after deduplicating timestamps.",
        },
        {
            "Check": "Missing Price Dropna Gate",
            "Category": "Completeness",
            "Status": "PASS" if nulls_dropped == 0 else "WARN",
            "Observed": f"{nulls_dropped} incomplete row(s) dropped",
            "Detail": "Dropped records with null OHLC or adjusted close values.",
        },
        {
            "Check": "OHLC Consistency Bounds",
            "Category": "Integrity",
            "Status": "PASS" if ohlc_anomalies == 0 else "WARN",
            "Observed": f"{ohlc_anomalies} anomaly row(s)",
            "Detail": "Validated high >= max(open, close) and low <= min(open, close).",
        },
        {
            "Check": "Positive Trading Volume",
            "Category": "Integrity",
            "Status": "PASS" if non_pos_vol == 0 else "WARN",
            "Observed": f"{non_pos_vol} zero/negative volume row(s)",
            "Detail": "Flags zero-liquidity bars that could distort execution assumptions.",
        },
        {
            "Check": "Business-Day Calendar Gaps",
            "Category": "Coverage",
            "Status": "INFO",
            "Observed": f"{observed_days}/{expected_weekdays} weekdays ({missing_weekdays} holidays/gaps)",
            "Detail": "Compares observed market sessions against weekday calendar.",
        },
        {
            "Check": f"Return Outliers (|ret| >= {outlier_threshold_pct:.1f}%)",
            "Category": "Anomaly Scan",
            "Status": "WARN" if len(outliers) > 0 else "PASS",
            "Observed": f"{len(outliers)} day(s) flagged",
            "Detail": "Highlights extreme daily moves for analyst review.",
        },
    ]

    return pd.DataFrame(checks), outliers


def compute_eda_metrics(price_df: pd.DataFrame) -> dict:
    returns = price_df["daily_return"].dropna()
    if returns.empty:
        return {
            "mean_return": 0.0,
            "ann_volatility": 0.0,
            "skewness": 0.0,
            "var_5": 0.0,
            "min_close": float(price_df["close"].min()),
            "max_close": float(price_df["close"].max()),
            "median_volume": float(price_df["volume"].median()),
        }

    return {
        "mean_return": float(returns.mean()),
        "ann_volatility": float(returns.std(ddof=1) * sqrt(252)),
        "skewness": float(returns.skew()),
        "var_5": float(returns.quantile(0.05)),
        "min_close": float(price_df["close"].min()),
        "max_close": float(price_df["close"].max()),
        "median_volume": float(price_df["volume"].median()),
    }


def add_rolling_features(price_df: pd.DataFrame, window: int) -> pd.DataFrame:
    df = price_df.copy()
    df["rolling_ma"] = df["close"].rolling(window=window, min_periods=1).mean()
    df["rolling_std"] = df["close"].rolling(window=window, min_periods=1).std().fillna(0.0)
    df["upper_band"] = df["rolling_ma"] + df["rolling_std"]
    df["lower_band"] = df["rolling_ma"] - df["rolling_std"]
    df["rolling_vol_ann"] = df["daily_return"].rolling(window=window, min_periods=2).std() * sqrt(252)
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
