from fastapi import APIRouter
from app.models.responses import HistoryLogsResponse
from app.data.backtest_history import fetch_backtests

router = APIRouter(prefix="/api", tags=["history"])
@router.get("/history", response_model=list[HistoryLogsResponse])
def get_history() -> list[HistoryLogsResponse]:
    # Load saved backtest history records for API clients.
    histories = fetch_backtests()

    return [
        HistoryLogsResponse(
            id=history["id"],
            created_at=history["created_at"],
            initial_capital=history["initial_capital"],
            final_value=history["final_value"],
            total_pnl=history["total_pnl"],
            total_return=history["total_return"],
            trade_count=history["trade_count"],
            ticker=history.get("ticker"),
            start_date=history.get("start_date"),
            end_date=history.get("end_date"),
            data_type=history.get("data_type"),
            strategy_summary=history.get("strategy_summary"),
            daily_values=history.get("daily_values", []),
        )
        for history in histories
    ]
