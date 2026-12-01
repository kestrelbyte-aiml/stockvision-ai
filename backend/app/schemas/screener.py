"""Pydantic schemas for technical & multi-market stock screening."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.db.models import ExchangeCode


class ScreenerItemResponse(BaseModel):
    """Screened stock snapshot derived strictly from verified market OHLCV."""

    symbol: str
    exchange: ExchangeCode
    provider_symbol: str
    name: str
    sector: Optional[str] = None
    currency: str
    market_region: str
    last_price: float
    change_percent: float
    volume: Optional[int] = None
    rsi14: Optional[float] = None
    sma20: Optional[float] = None
    sma50: Optional[float] = None
    macd_histogram: Optional[float] = None
    trend_bias: str
    source: str
    feed_type: str
    as_of_utc: datetime


class ScreenerResponse(BaseModel):
    """Screener result payload with coverage & unavailable telemetry."""

    total_scanned: int
    matched_count: int
    unavailable_count: int
    source: str
    feed_type: str
    items: List[ScreenerItemResponse]
