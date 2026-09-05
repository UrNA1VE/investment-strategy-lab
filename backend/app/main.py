from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.backtest import router as backtest_router
from app.api.health import router as health_router
from app.api.prices import router as prices_router
from app.api.history import router as history_router
from app.core.config import BACKTEST_HISTORY_PATH, STORAGE_DIR


@asynccontextmanager
async def lifespan(app: FastAPI):
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    BACKTEST_HISTORY_PATH.write_text("[]", encoding="utf-8")
    yield


app = FastAPI(
    title="Cloud Investment Strategy Lab API",
    description="Backend API for a cloud-ready investment strategy backtesting platform.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(prices_router)
app.include_router(backtest_router)
app.include_router(history_router)