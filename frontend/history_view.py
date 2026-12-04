from __future__ import annotations

from urllib.error import HTTPError, URLError

import pandas as pd
import streamlit as st

from api_client import get_json
from charts import history_comparison_chart


def render_history() -> None:
    try:
        histories = get_json("/api/history")
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8")
        st.error(f"Backend returned an error: {error_body}")
        return
    except URLError:
        st.error("FastAPI backend is not running. Start it with: uvicorn app.main:app --reload")
        return

    if not histories:
        st.info("No persisted backtest runs yet. Execute a backtest to record history.")
        return

    history_df = pd.DataFrame(histories)
    history_df = history_df.sort_values("created_at", ascending=False).reset_index(drop=True)

    display_df = history_df.copy()
    display_df["ticker"] = display_df.get("ticker", pd.Series(["—"] * len(display_df))).fillna("—")
    display_df["window"] = (
        display_df.get("start_date", pd.Series([""] * len(display_df))).fillna("")
        + " → "
        + display_df.get("end_date", pd.Series([""] * len(display_df))).fillna("")
    ).str.strip(" →")
    display_df["window"] = display_df["window"].replace("", "—")
    display_df["strategy_summary"] = display_df.get(
        "strategy_summary", pd.Series(["—"] * len(display_df))
    ).fillna("—")
    display_df["total_return_pct"] = (display_df["total_return"] * 100).map(lambda v: f"{v:+.2f}%")
    display_df["final_value_fmt"] = display_df["final_value"].map(lambda v: f"${v:,.2f}")
    display_df["total_pnl_fmt"] = display_df["total_pnl"].map(lambda v: f"${v:+,.2f}")

    st.subheader("Persisted Experiment Log")
    st.dataframe(
        display_df[
            [
                "created_at",
                "ticker",
                "window",
                "strategy_summary",
                "final_value_fmt",
                "total_pnl_fmt",
                "total_return_pct",
                "trade_count",
            ]
        ].rename(
            columns={
                "created_at": "Timestamp (UTC)",
                "ticker": "Ticker",
                "window": "Date Range",
                "strategy_summary": "Rule Specification",
                "final_value_fmt": "Final Value",
                "total_pnl_fmt": "PnL",
                "total_return_pct": "Return",
                "trade_count": "Signals",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    comparable = [
        h for h in histories if isinstance(h.get("daily_values"), list) and len(h["daily_values"]) > 0
    ]
    if len(comparable) >= 2:
        st.subheader("Multi-Run Equity Curve Comparison")
        labels_to_records: dict[str, dict] = {}
        for idx, rec in enumerate(reversed(comparable)):
            ticker = rec.get("ticker") or "Run"
            ret_pct = rec["total_return"] * 100
            ts = rec["created_at"][:19].replace("T", " ")
            label = f"#{idx + 1} | {ticker} ({ret_pct:+.2f}%) | {ts}"
            labels_to_records[label] = rec

        all_labels = list(labels_to_records.keys())
        selected_labels = st.multiselect(
            "Select 2 or more runs to overlay cumulative return curves:",
            options=all_labels,
            default=all_labels[: min(3, len(all_labels))],
        )

        if len(selected_labels) >= 2:
            rows = []
            for label in selected_labels:
                rec = labels_to_records[label]
                init_cap = float(rec["initial_capital"]) or 1.0
                for dv in rec["daily_values"]:
                    rows.append(
                        {
                            "run_label": label,
                            "date": pd.to_datetime(dv["date"]),
                            "total_value": float(dv["total_value"]),
                            "cum_return": float(dv["total_value"]) / init_cap - 1.0,
                        }
                    )
            compare_df = pd.DataFrame(rows)
            st.altair_chart(history_comparison_chart(compare_df), use_container_width=True)
        else:
            st.caption("Select at least 2 runs above to compare equity curves.")
    elif len(histories) > 0:
        st.caption(
            "Run at least 2 backtests under the updated API to overlay multi-run equity curves here."
        )
