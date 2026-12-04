from datetime import datetime, timezone
import json
from uuid import uuid4

from app.core.config import BACKTEST_HISTORY_PATH, STORAGE_DIR

MAX_HISTORY_RECORDS = 50


def save_backtests(summary: dict, metadata: dict | None = None) -> None:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    if not BACKTEST_HISTORY_PATH.exists():
        BACKTEST_HISTORY_PATH.write_text("[]", encoding="utf-8")

    raw_text = BACKTEST_HISTORY_PATH.read_text(encoding="utf-8").strip()
    history = json.loads(raw_text) if raw_text else []

    new_record = {
        "id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        **summary,
        **(metadata or {}),
    }
    history.append(new_record)
    history = history[-MAX_HISTORY_RECORDS:]
    BACKTEST_HISTORY_PATH.write_text(json.dumps(history, indent=2), encoding="utf-8")


def fetch_backtests() -> list[dict]:
    if not BACKTEST_HISTORY_PATH.exists():
        return []
    raw_text = BACKTEST_HISTORY_PATH.read_text(encoding="utf-8").strip()
    return json.loads(raw_text) if raw_text else []
