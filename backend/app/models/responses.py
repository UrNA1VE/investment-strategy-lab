from datetime import date

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    service: str


class DataQualityReport(BaseModel):
    raw_row_count: int
    cleaned_row_count: int
    duplicates_removed: int
    missing_values_dropped: int
    ohlc_anomalies_count: int
    non_positive_volume_count: int
    required_columns_present: bool
    date_sorted: bool
    min_date: str | None = None
    max_date: str | None = None


class PriceBarResponse(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    adjusted_close: float
    volume: int


class PriceDataResponse(BaseModel):
    stock_name: str
    start_date: date
    end_date: date
    data_type: str
    row_count: int
    prices: list[PriceBarResponse]
    quality_report: DataQualityReport | None = None


class DailyValueResponse(BaseModel):
    date: date
    cash: float
    positions_value: float
    total_value: float


class TradeResponse(BaseModel):
    stock_name: str
    trade_date: date
    side: str
    quantity: int
    price: float
    trade_detail: str


class BacktestResponse(BaseModel):
    # Response returned after the API runs the portfolio backtest.
    summary: dict
    daily_values: list[DailyValueResponse]
    trades: list[TradeResponse]

class HistoryLogsResponse(BaseModel):
    id: str
    created_at: str
    initial_capital: float
    final_value: float
    total_pnl: float
    total_return: float
    trade_count: int
    ticker: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    data_type: str | None = None
    strategy_summary: str | None = None
    daily_values: list[DailyValueResponse] = Field(default_factory=list)

