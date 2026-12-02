"""Market search, verified quotes, and OHLCV historical data routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, User
from app.schemas.markets import (
    HistoricalMarketResponse,
    InstrumentSearchResult,
    MarketQuoteResponse,
)
from app.services.market_data.catalog import search_instruments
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
    """Search Indian (NSE/BSE) and International (NASDAQ/NYSE) tickers."""
    return search_instruments(query=q, exchange=exchange)


@router.get("/ticker-tape", response_model=List[MarketQuoteResponse])
async def get_market_ticker_tape(
    _current_user: User = Depends(get_current_user),
) -> List[MarketQuoteResponse]:
    """Return live verified flagship quotes across NSE, NASDAQ, and FOREX."""
    return await market_data_provider.get_ticker_tape()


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
