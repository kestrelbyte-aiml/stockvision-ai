"""Market search, verified quotes, OHLCV history, dashboard, comparison, and stock detail routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, User
from app.db.session import get_db_session
from app.schemas.markets import (
    AdvancedDashboardResponse,
    FinancialPeriodRow,
    FundamentalProfile,
    HistoricalMarketResponse,
    InstrumentSearchResult,
    MarketQuoteResponse,
    StockComparisonResponse,
    StockDetailResponse,
)
from app.services.market_data.catalog import search_instruments
from app.services.market_data.dashboard_service import (
    get_advanced_dashboard,
    get_stock_comparison,
    get_stock_detail,
)
from app.services.market_data.provider import (
    MarketDataUnavailableError,
    market_data_provider,
)

router = APIRouter(prefix="/markets", tags=["Markets & Charts"])


@router.get("/search", response_model=List[InstrumentSearchResult])
async def search_market_instruments(
    q: str = Query(default="", max_length=40),
    exchange: Optional[ExchangeCode] = Query(default=None),
    _current_user: User = Depends(get_current_user),
) -> List[InstrumentSearchResult]:
    """Search equities, indices, crypto, and forex across supported exchanges."""
    return search_instruments(query=q, exchange=exchange)


@router.get("/ticker-tape", response_model=List[MarketQuoteResponse])
async def get_market_ticker_tape(
    _current_user: User = Depends(get_current_user),
) -> List[MarketQuoteResponse]:
    """Return live verified flagship quotes across NSE, NASDAQ, Indices, Crypto, and Forex."""
    return await market_data_provider.get_ticker_tape()


@router.get("/dashboard", response_model=AdvancedDashboardResponse)
async def get_market_dashboard(
    refresh: bool = Query(default=False),
    _current_user: User = Depends(get_current_user),
) -> AdvancedDashboardResponse:
    """Return global indices, crypto, movers, unusual volume, sector rotation, heatmap, and calendar feeds."""
    return await get_advanced_dashboard(force_refresh=refresh)


@router.get("/compare", response_model=StockComparisonResponse)
async def compare_market_stocks(
    symbols: str = Query(..., description="Comma-separated SYMBOL:EXCHANGE tokens (up to 4)"),
    period: str = Query(default="6mo"),
    _current_user: User = Depends(get_current_user),
) -> StockComparisonResponse:
    """Compare up to 4 instruments simultaneously on normalized price performance & fundamentals."""
    return await get_stock_comparison(symbols_param=symbols, period=period)


@router.get("/stocks/{exchange}/{symbol}/detail", response_model=StockDetailResponse)
async def get_stock_full_detail(
    exchange: ExchangeCode,
    symbol: str,
    interval: str = Query(default="1d"),
    period: str = Query(default="6mo"),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StockDetailResponse:
    """Return complete Stock Detail page payload: OHLCV, indicators, fundamentals, news, AI & DNA."""
    return await get_stock_detail(db=db, symbol=symbol, exchange=exchange, interval=interval, period=period)


@router.get("/stocks/{exchange}/{symbol}/fundamentals", response_model=dict)
async def get_stock_fundamentals(
    exchange: ExchangeCode,
    symbol: str,
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Return verified company fundamentals and income/balance-sheet snapshots when available."""
    profile, financials, earnings = await market_data_provider.get_fundamentals_and_financials(
        symbol=symbol, exchange=exchange
    )
    return {
        "profile": profile.model_dump(),
        "financials": [f.model_dump() for f in financials],
        "next_earnings": earnings.model_dump() if earnings else None,
    }


@router.get("/quote", response_model=MarketQuoteResponse)
async def get_market_quote(
    symbol: str = Query(..., min_length=1, max_length=30),
    exchange: ExchangeCode = Query(default=ExchangeCode.NSE),
    _current_user: User = Depends(get_current_user),
) -> MarketQuoteResponse:
    """Return latest verified quote with explicit source and delay metadata."""
    try:
        return await market_data_provider.get_quote(symbol=symbol, exchange=exchange)
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get("/history", response_model=HistoricalMarketResponse)
async def get_market_history(
    symbol: str = Query(..., min_length=1, max_length=30),
    exchange: ExchangeCode = Query(default=ExchangeCode.NSE),
    interval: str = Query(default="1d"),
    period: str = Query(default="6mo"),
    indicators: Optional[str] = Query(default=None),
    _current_user: User = Depends(get_current_user),
) -> HistoricalMarketResponse:
    """Return verified OHLCV candles and computed technical indicators."""
    requested_indicators = (
        {item.strip() for item in indicators.split(",") if item.strip()}
        if indicators
        else None
    )
    try:
        return await market_data_provider.get_historical_candles(
            symbol=symbol,
            exchange=exchange,
            interval=interval,
            period=period,
            indicators=requested_indicators,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
