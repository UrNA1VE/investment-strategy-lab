from __future__ import annotations

from urllib.error import HTTPError, URLError

import pandas as pd
import streamlit as st

from api_client import get_json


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

    history_df = pd.DataFrame(histories)
    if history_df.empty:
        st.info("No backtest history yet.")
        return

    st.subheader("Backtest History")
    st.dataframe(
        history_df[
            [
                "created_at",
                "initial_capital",
                "final_value",
                "total_pnl",
                "total_return",
                "trade_count",
            ]
        ],
        use_container_width=True,
    )
