from __future__ import annotations

import altair as alt
import pandas as pd


def price_outlier_chart(price_df: pd.DataFrame, outlier_threshold_pct: float) -> alt.LayerChart:
    df = price_df.copy()
    df["is_outlier"] = df["daily_return"].abs() >= (outlier_threshold_pct / 100.0)

    base = alt.Chart(df).encode(x=alt.X("date:T", title="Date"))

    line = base.mark_line(color="#2563EB", strokeWidth=2).encode(
        y=alt.Y("close:Q", title="Close Price ($)", scale=alt.Scale(zero=False)),
        tooltip=[
            alt.Tooltip("date:T", title="Date"),
            alt.Tooltip("close:Q", title="Close", format="$,.2f"),
            alt.Tooltip("daily_return:Q", title="Daily Return", format=".2%"),
            alt.Tooltip("volume:Q", title="Volume", format=","),
        ],
    )

    outliers = (
        alt.Chart(df[df["is_outlier"]])
        .mark_circle(color="#DC2626", size=95)
        .encode(
            x="date:T",
            y="close:Q",
            tooltip=[
                alt.Tooltip("date:T", title="Outlier Date"),
                alt.Tooltip("close:Q", title="Close", format="$,.2f"),
                alt.Tooltip("daily_return:Q", title="Daily Return", format=".2%"),
            ],
        )
    )

    return alt.layer(line, outliers).properties(height=320).interactive()


def return_distribution_chart(price_df: pd.DataFrame, mean_ret: float, var_5: float) -> alt.LayerChart:
    returns_df = price_df[["date", "daily_return"]].dropna().copy()
    returns_df["ret_pct"] = returns_df["daily_return"] * 100.0

    hist = (
        alt.Chart(returns_df)
        .mark_bar(color="#3B82F6", opacity=0.75)
        .encode(
            x=alt.X("ret_pct:Q", bin=alt.Bin(maxbins=28), title="Daily Return (%)"),
            y=alt.Y("count():Q", title="Trading Days"),
            tooltip=[alt.Tooltip("count():Q", title="Days in Bin")],
        )
    )

    markers = pd.DataFrame(
        [
            {"label": f"Mean ({mean_ret * 100:.2f}%)", "value": mean_ret * 100.0, "color": "#0F766E"},
            {"label": f"5% VaR ({var_5 * 100:.2f}%)", "value": var_5 * 100.0, "color": "#DC2626"},
        ]
    )

    rules = (
        alt.Chart(markers)
        .mark_rule(strokeDash=[5, 4], strokeWidth=2)
        .encode(
            x="value:Q",
            color=alt.Color("label:N", title="Reference"),
            tooltip=[alt.Tooltip("label:N", title="Metric")],
        )
    )

    return alt.layer(hist, rules).properties(height=300)


def rolling_band_chart(rolling_df: pd.DataFrame, window: int) -> alt.Chart:
    base = alt.Chart(rolling_df).encode(x=alt.X("date:T", title="Date"))

    band = base.mark_area(color="#93C5FD", opacity=0.25).encode(
        y=alt.Y("lower_band:Q", title="Price ($)", scale=alt.Scale(zero=False)),
        y2="upper_band:Q",
    )

    close_line = base.mark_line(color="#1E3A8A", strokeWidth=2).encode(
        y=alt.Y("close:Q", scale=alt.Scale(zero=False)),
        tooltip=[
            alt.Tooltip("date:T", title="Date"),
            alt.Tooltip("close:Q", title="Close", format="$,.2f"),
            alt.Tooltip("rolling_ma:Q", title=f"SMA({window})", format="$,.2f"),
            alt.Tooltip("rolling_vol_ann:Q", title="Ann. Volatility", format=".1%"),
        ],
    )

    ma_line = base.mark_line(color="#F59E0B", strokeWidth=2, strokeDash=[4, 3]).encode(
        y="rolling_ma:Q"
    )

    return alt.layer(band, close_line, ma_line).properties(height=320).interactive()


def rolling_volatility_volume_chart(rolling_df: pd.DataFrame, window: int) -> alt.Chart:
    base = alt.Chart(rolling_df).encode(x=alt.X("date:T", title="Date"))

    vol_line = base.mark_line(color="#7C3AED", strokeWidth=2).encode(
        y=alt.Y("rolling_vol_ann:Q", title=f"{window}d Ann. Volatility", axis=alt.Axis(format=".0%")),
        tooltip=[
            alt.Tooltip("date:T", title="Date"),
            alt.Tooltip("rolling_vol_ann:Q", title="Ann. Volatility", format=".1%"),
            alt.Tooltip("volume:Q", title="Volume", format=","),
        ],
    )
    return vol_line.properties(height=220).interactive()


def price_and_signals_chart(
    price_df: pd.DataFrame,
    trades_df: pd.DataFrame,
    strategies: list[dict],
    show_invalid: bool = False,
) -> alt.LayerChart:
    df = price_df.copy()
    layers: list[alt.Chart] = []

    base = alt.Chart(df).encode(x=alt.X("date:T", title="Date"))
    price_line = base.mark_line(color="#1D4ED8", strokeWidth=2).encode(
        y=alt.Y("close:Q", title="Stock Price ($)", scale=alt.Scale(zero=False)),
        tooltip=[
            alt.Tooltip("date:T", title="Date"),
            alt.Tooltip("close:Q", title="Close", format="$,.2f"),
            alt.Tooltip("daily_return:Q", title="Daily Return", format=".2%"),
        ],
    )
    layers.append(price_line)

    # Overlay MA or Price trigger thresholds derived from active rules
    seen_ma_windows: set[int] = set()
    seen_trigger_prices: set[float] = set()
    for strat in strategies:
        cond = strat.get("condition", {})
        if cond.get("type") == "moving_avg" and cond.get("window"):
            w = int(cond["window"])
            if w not in seen_ma_windows:
                seen_ma_windows.add(w)
                ma_col = f"ma_{w}"
                df[ma_col] = df["close"].rolling(window=w, min_periods=w).mean()
                ma_line = (
                    alt.Chart(df.dropna(subset=[ma_col]))
                    .mark_line(color="#F59E0B", strokeDash=[5, 3], strokeWidth=1.8)
                    .encode(
                        x="date:T",
                        y=alt.Y(f"{ma_col}:Q"),
                        tooltip=[
                            alt.Tooltip("date:T", title="Date"),
                            alt.Tooltip(f"{ma_col}:Q", title=f"MA({w})", format="$,.2f"),
                        ],
                    )
                )
                layers.append(ma_line)
        elif cond.get("type") == "price" and cond.get("trigger_price"):
            tp = float(cond["trigger_price"])
            if tp not in seen_trigger_prices:
                seen_trigger_prices.add(tp)
                ref_df = pd.DataFrame([{"trigger_price": tp, "label": f"Trigger ${tp:,.2f}"}])
                layers.append(
                    alt.Chart(ref_df)
                    .mark_rule(color="#6B7280", strokeDash=[4, 4], strokeWidth=1.5)
                    .encode(y="trigger_price:Q", tooltip=[alt.Tooltip("label:N", title="Rule Threshold")])
                )

    if not trades_df.empty:
        tdf = trades_df.copy()
        tdf["trade_date"] = pd.to_datetime(tdf["trade_date"])

        buys = tdf[tdf["side"] == "BUY"]
        if not buys.empty:
            layers.append(
                alt.Chart(buys)
                .mark_point(shape="triangle-up", color="#16A34A", filled=True, size=150)
                .encode(
                    x="trade_date:T",
                    y="price:Q",
                    tooltip=[
                        alt.Tooltip("trade_date:T", title="Trade Date"),
                        alt.Tooltip("side:N", title="Action"),
                        alt.Tooltip("quantity:Q", title="Shares"),
                        alt.Tooltip("price:Q", title="Exec Price", format="$,.2f"),
                        alt.Tooltip("trade_detail:N", title="Detail"),
                    ],
                )
            )

        sells = tdf[tdf["side"] == "SELL"]
        if not sells.empty:
            layers.append(
                alt.Chart(sells)
                .mark_point(shape="triangle-down", color="#DC2626", filled=True, size=150)
                .encode(
                    x="trade_date:T",
                    y="price:Q",
                    tooltip=[
                        alt.Tooltip("trade_date:T", title="Trade Date"),
                        alt.Tooltip("side:N", title="Action"),
                        alt.Tooltip("quantity:Q", title="Shares"),
                        alt.Tooltip("price:Q", title="Exec Price", format="$,.2f"),
                        alt.Tooltip("trade_detail:N", title="Detail"),
                    ],
                )
            )

        if show_invalid:
            invalids = tdf[tdf["side"] == "INVALID"]
            if not invalids.empty:
                layers.append(
                    alt.Chart(invalids)
                    .mark_point(shape="cross", color="#D97706", size=90, strokeWidth=2)
                    .encode(
                        x="trade_date:T",
                        y="price:Q",
                        tooltip=[
                            alt.Tooltip("trade_date:T", title="Signal Date"),
                            alt.Tooltip("side:N", title="Status"),
                            alt.Tooltip("price:Q", title="Price", format="$,.2f"),
                            alt.Tooltip("trade_detail:N", title="Reason"),
                        ],
                    )
                )

    return alt.layer(*layers).properties(height=360).interactive()


def benchmark_equity_chart(portfolio_df: pd.DataFrame) -> alt.Chart:
    melted = portfolio_df[["date", "total_value", "buy_hold_value"]].melt(
        id_vars=["date"],
        value_vars=["total_value", "buy_hold_value"],
        var_name="series",
        value_name="value",
    )
    melted["series"] = melted["series"].map(
        {"total_value": "Strategy Portfolio", "buy_hold_value": "Buy & Hold Benchmark"}
    )

    selection = alt.selection_point(fields=["series"], bind="legend")

    return (
        alt.Chart(melted)
        .mark_line(strokeWidth=2.3)
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("value:Q", title="Portfolio Value ($)", scale=alt.Scale(zero=False)),
            color=alt.Color(
                "series:N",
                title="Series (Click Legend)",
                scale=alt.Scale(
                    domain=["Strategy Portfolio", "Buy & Hold Benchmark"],
                    range=["#059669", "#64748B"],
                ),
            ),
            opacity=alt.condition(selection, alt.value(1.0), alt.value(0.2)),
            tooltip=[
                alt.Tooltip("date:T", title="Date"),
                alt.Tooltip("series:N", title="Series"),
                alt.Tooltip("value:Q", title="Value", format="$,.2f"),
            ],
        )
        .add_params(selection)
        .properties(height=360)
        .interactive()
    )


def capital_allocation_chart(portfolio_df: pd.DataFrame) -> alt.Chart:
    melted = portfolio_df[["date", "cash", "positions_value"]].melt(
        id_vars=["date"],
        value_vars=["positions_value", "cash"],
        var_name="bucket",
        value_name="amount",
    )
    melted["bucket"] = melted["bucket"].map(
        {"positions_value": "Invested Equity", "cash": "Cash Reserve"}
    )

    return (
        alt.Chart(melted)
        .mark_area(opacity=0.8)
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("amount:Q", title="Capital ($)", stack="zero"),
            color=alt.Color(
                "bucket:N",
                title="Allocation",
                scale=alt.Scale(
                    domain=["Invested Equity", "Cash Reserve"],
                    range=["#2563EB", "#CBD5E1"],
                ),
            ),
            tooltip=[
                alt.Tooltip("date:T", title="Date"),
                alt.Tooltip("bucket:N", title="Component"),
                alt.Tooltip("amount:Q", title="Amount", format="$,.2f"),
            ],
        )
        .properties(height=260)
        .interactive()
    )


def drawdown_chart(portfolio_df: pd.DataFrame) -> alt.Chart:
    return (
        alt.Chart(portfolio_df)
        .mark_area(color="#EF4444", opacity=0.35, line={"color": "#DC2626", "strokeWidth": 1.8})
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("drawdown:Q", title="Drawdown", axis=alt.Axis(format=".1%")),
            tooltip=[
                alt.Tooltip("date:T", title="Date"),
                alt.Tooltip("drawdown:Q", title="Drawdown", format=".2%"),
                alt.Tooltip("total_value:Q", title="Portfolio Value", format="$,.2f"),
            ],
        )
        .properties(height=260)
        .interactive()
    )


def sensitivity_comparison_chart(sweep_df: pd.DataFrame) -> alt.Chart:
    return (
        alt.Chart(sweep_df)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("variation:N", title="Parameter Variation", sort=None),
            y=alt.Y("total_return:Q", title="Total Return", axis=alt.Axis(format=".1%")),
            color=alt.condition(
                alt.datum.total_return >= 0,
                alt.value("#10B981"),
                alt.value("#EF4444"),
            ),
            tooltip=[
                alt.Tooltip("variation:N", title="Variation"),
                alt.Tooltip("total_return:Q", title="Total Return", format=".2%"),
                alt.Tooltip("final_value:Q", title="Final Value", format="$,.2f"),
                alt.Tooltip("trade_count:Q", title="Signals/Trades"),
            ],
        )
        .properties(height=240)
    )


def history_comparison_chart(compare_df: pd.DataFrame) -> alt.Chart:
    return (
        alt.Chart(compare_df)
        .mark_line(strokeWidth=2.2)
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("cum_return:Q", title="Cumulative Return", axis=alt.Axis(format=".1%")),
            color=alt.Color("run_label:N", title="Backtest Run"),
            tooltip=[
                alt.Tooltip("run_label:N", title="Run"),
                alt.Tooltip("date:T", title="Date"),
                alt.Tooltip("cum_return:Q", title="Return", format=".2%"),
                alt.Tooltip("total_value:Q", title="Value", format="$,.2f"),
            ],
        )
        .properties(height=320)
        .interactive()
    )
