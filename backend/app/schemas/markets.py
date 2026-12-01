"""Pydantic schemas for verified market quotes, OHLCV history, and indicators."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.db.models import ExchangeCode


class InstrumentSearchResult(BaseModel):
    """Searchable equity across Indian and International markets."""

    symbol: str
    exchange: ExchangeCode
    provider_symbol: str
    name: str
    sector: Optional[str] = None
    currency: str
    market_region: str


class MarketQuoteResponse(BaseModel):
    """Normalized market quote with explicit provenance and freshness."""

    symbol: str
    exchange: ExchangeCode
    provider_symbol: str
    name: str
    currency: str
    last_price: float
    previous_close: float
    change: float
    change_percent: float
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    day_open: Optional[float] = None
    volume: Optional[int] = None
    as_of_utc: datetime
    market_status: str
    source: str
    feed_type: str
    is_delayed: bool


class CandleBar(BaseModel):
    """Normalized OHLCV candlestick bar (time in UTC epoch seconds)."""

    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class IndicatorPoint(BaseModel):
    """Single scalar indicator value aligned to a candle timestamp."""

    time: int
    value: Optional[float] = None


class MacdPoint(BaseModel):
    """MACD line, signal line, and histogram value aligned to candle timestamp."""

    time: int
    macd: Optional[float] = None
    signal: Optional[float] = None
    histogram: Optional[float] = None


class BollingerPoint(BaseModel):
    """Bollinger Bands upper, middle, and lower values."""

    time: int
    upper: Optional[float] = None
    middle: Optional[float] = None
    lower: Optional[float] = None


class IndicatorBundle(BaseModel):
    """Requested technical indicator series computed from verified OHLCV."""

    sma20: List[IndicatorPoint] = []
    sma50: List[IndicatorPoint] = []
    ema12: List[IndicatorPoint] = []
    ema26: List[IndicatorPoint] = []
    vwap: List[IndicatorPoint] = []
    rsi14: List[IndicatorPoint] = []
    atr14: List[IndicatorPoint] = []
    macd: List[MacdPoint] = []
    bollinger: List[BollingerPoint] = []


class HistoricalMarketResponse(BaseModel):
    """Historical OHLCV bars and technical indicators with source provenance."""

    symbol: str
    exchange: ExchangeCode
    provider_symbol: str
    name: str
    currency: str
    interval: str
    period: str
    market_status: str
    source: str
    feed_type: str
    is_delayed: bool
    as_of_utc: datetime
    candles: List[CandleBar]
    indicators: IndicatorBundle
