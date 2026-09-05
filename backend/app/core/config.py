from pydantic import BaseModel


class AppConfig(BaseModel):
    service_name: str = "cloud-investment-strategy-lab"
    environment: str = "local"


settings = AppConfig()

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BASE_DIR / "storage"
BACKTEST_HISTORY_PATH = STORAGE_DIR / "backtests.json"
