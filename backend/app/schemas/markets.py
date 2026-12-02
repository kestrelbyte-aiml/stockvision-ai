"""Pydantic schemas for verified market quotes, OHLCV history, fundamentals, and dashboard."""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel

from app.db.models import ExchangeCode


class InstrumentSearchResult(BaseModel):
    """Searchable equity, index, crypto, or forex across supported markets."""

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
    sector: Optional[str] = None
    market_region: Optional[str] = None
    last_price: float
    previous_close: float
    change: float
    change_percent: float
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    day_open: Optional[float] = None
    fifty_two_week_high: Optional[float] = None
    fifty_two_week_low: Optional[float] = None
    market_cap: Optional[float] = None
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


class FundamentalProfile(BaseModel):
    """Verified company overview, valuation, and profitability metrics."""

    available: bool
    source: str
    unavailable_reason: Optional[str] = None
    long_business_summary: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    website: Optional[str] = None
    country: Optional[str] = None
    employees: Optional[int] = None
    market_cap: Optional[float] = None
    trailing_pe: Optional[float] = None
    forward_pe: Optional[float] = None
    price_to_book: Optional[float] = None
    dividend_yield: Optional[float] = None
    beta: Optional[float] = None
    roe: Optional[float] = None
    profit_margin: Optional[float] = None
    operating_margin: Optional[float] = None
    revenue_growth: Optional[float] = None
    earnings_growth: Optional[float] = None
    debt_to_equity: Optional[float] = None
    current_ratio: Optional[float] = None
    free_cash_flow: Optional[float] = None
    target_mean_price: Optional[float] = None
    recommendation_key: Optional[str] = None


class FinancialPeriodRow(BaseModel):
    """Annual or quarterly income/balance-sheet snapshot from upstream filings."""

    period_end: str
    total_revenue: Optional[float] = None
    gross_profit: Optional[float] = None
    operating_income: Optional[float] = None
    net_income: Optional[float] = None
    total_assets: Optional[float] = None
    total_debt: Optional[float] = None


class UnusualVolumeItem(BaseModel):
    """Stock showing elevated relative trading volume vs 20-day baseline."""

    symbol: str
    exchange: ExchangeCode
    name: str
    currency: str
    last_price: float
    change_percent: float
    volume: int
    avg_volume_20d: float
    volume_ratio: float


class SectorPerformanceItem(BaseModel):
    """Aggregated sector performance and rotation metrics from tracked stocks."""

    sector: str
    stock_count: int
    avg_change_pct: float
    avg_5d_return_pct: Optional[float] = None
    avg_20d_return_pct: Optional[float] = None
    leader_symbol: str
    leader_change_pct: float


class HeatmapTile(BaseModel):
    """Market heatmap square representing a tracked equity or crypto instrument."""

    symbol: str
    exchange: ExchangeCode
    name: str
    sector: str
    region: str
    currency: str
    last_price: float
    change_percent: float
    volume: Optional[int] = None


class EarningsEventItem(BaseModel):
    """Verified upcoming or recent corporate earnings event."""

    symbol: str
    exchange: ExchangeCode
    name: str
    earnings_date: str
    eps_estimate: Optional[float] = None
    source: str


class InstitutionalFeedBlock(BaseModel):
    """Status-honest institutional data feed block (Earnings / IPO / FII-DII)."""

    available: bool
    status: str
    source: str
    message: str
    items: List[Dict[str, object]] = []


class AdvancedDashboardResponse(BaseModel):
    """Comprehensive Market Dashboard payload with indices, movers, sector rotation, and heatmap."""

    as_of_utc: datetime
    source: str
    is_delayed: bool
    indices: List[MarketQuoteResponse]
    crypto: List[MarketQuoteResponse]
    top_gainers: List[MarketQuoteResponse]
    top_losers: List[MarketQuoteResponse]
    most_active: List[MarketQuoteResponse]
    unusual_volume: List[UnusualVolumeItem]
    sectors: List[SectorPerformanceItem]
    heatmap: List[HeatmapTile]
    earnings_calendar: List[EarningsEventItem]
    ipo_centre: InstitutionalFeedBlock
    fii_dii_activity: InstitutionalFeedBlock


class StockComparisonItem(BaseModel):
    """Normalized multi-stock comparison entry (up to 4 stocks)."""

    quote: MarketQuoteResponse
    fundamentals: FundamentalProfile
    normalized_series: List[IndicatorPoint]
    return_1m_pct: Optional[float] = None
    return_3m_pct: Optional[float] = None
    annualized_volatility_pct: Optional[float] = None


class StockComparisonResponse(BaseModel):
    """Multi-stock side-by-side comparison payload."""

    period: str
    items: List[StockComparisonItem]


class StockDetailResponse(BaseModel):
    """Full single-stock intelligence payload for Stock Detail pages."""

    quote: MarketQuoteResponse
    history: HistoricalMarketResponse
    fundamentals: FundamentalProfile
    financials: List[FinancialPeriodRow]
    recent_news: List[dict]
    forecast_history: List[dict]
    risk_summary: dict
    stock_dna: Optional[dict] = None
