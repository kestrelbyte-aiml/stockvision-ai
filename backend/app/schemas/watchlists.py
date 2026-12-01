"""Pydantic schemas for user watchlists and live quote enrichment."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.db.models import ExchangeCode
from app.schemas.markets import MarketQuoteResponse


class WatchlistCreateRequest(BaseModel):
    """Payload to create a new named watchlist."""

    name: str = Field(..., min_length=1, max_length=80)


class WatchlistAddItemRequest(BaseModel):
    """Payload to add an Indian or International equity to a watchlist."""

    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode = ExchangeCode.NSE


class WatchlistItemResponse(BaseModel):
    """Watchlist item enriched with instrument metadata and optional quote."""

    id: str
    watchlist_id: str
    instrument_id: str
    symbol: str
    exchange: ExchangeCode
    provider_symbol: str
    name: str
    sector: Optional[str] = None
    currency: str
    sort_order: int
    quote: Optional[MarketQuoteResponse] = None
    quote_error: Optional[str] = None


class WatchlistResponse(BaseModel):
    """User watchlist with ordered equity items."""

    id: str
    user_id: str
    name: str
    created_at: datetime
    items: List[WatchlistItemResponse]
