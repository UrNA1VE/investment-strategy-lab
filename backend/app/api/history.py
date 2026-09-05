from fastapi import APIRouter
from app.models.responses import HistoryLogsResponse
from app.data.backtest_history import fetch_backtests

router = APIRouter(prefix="/api", tags=["history"])
@router.get("/history", response_model=list[HistoryLogsResponse])
def get_history() -> list[HistoryLogsResponse]:
    # Load saved backtest history records for API clients.
    histories = fetch_backtests()

    return [HistoryLogsResponse(   
        id = history["id"],
        created_at = history["created_at"],
        initial_capital = history["initial_capital"],
        final_value = history["final_value"],
        total_pnl = history["total_pnl"],
        total_return = history["total_return"],
        trade_count = history["trade_count"],
        ) for history in histories]
