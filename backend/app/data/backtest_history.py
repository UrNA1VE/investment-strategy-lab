from app.core.config import BACKTEST_HISTORY_PATH, STORAGE_DIR
import json
from uuid import uuid4
from datetime import datetime, timezone


def save_backtests(summary: dict) -> None:

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    if not BACKTEST_HISTORY_PATH.exists():
        BACKTEST_HISTORY_PATH.write_text("[]", encoding="utf-8")

    history = BACKTEST_HISTORY_PATH.read_text(encoding="utf-8")
    history = json.loads(history)


    new_record = {
        "id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        **summary,
    }
    history.append(new_record)
    BACKTEST_HISTORY_PATH.write_text(json.dumps(history, indent=2), encoding="utf-8",)
    return


def fetch_backtests() -> list[dict]:
    if not BACKTEST_HISTORY_PATH.exists():
        return []
    history = BACKTEST_HISTORY_PATH.read_text(encoding="utf-8")
    return json.loads(history)
