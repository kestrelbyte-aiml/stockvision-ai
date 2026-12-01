"""Multi-market technical stock screener endpoint."""

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, User
from app.schemas.screener import ScreenerResponse
from app.services.screener.screener_service import run_stock_screener

router = APIRouter(prefix="/screener", tags=["Stock Screener"])


@router.get("", response_model=ScreenerResponse)
async def screen_stocks(
    region: Optional[str] = Query(default="ALL"),
    exchange: Optional[ExchangeCode] = Query(default=None),
    min_rsi: Optional[float] = Query(default=None, ge=0, le=100),
    max_rsi: Optional[float] = Query(default=None, ge=0, le=100),
    trend: Optional[str] = Query(default="ALL"),
    min_change_pct: Optional[float] = Query(default=None),
    max_change_pct: Optional[float] = Query(default=None),
    _current_user: User = Depends(get_current_user),
) -> ScreenerResponse:
    """Filter Indian and International equities using verified OHLCV indicators."""
    return await run_stock_screener(
        region=region,
        exchange=exchange,
        min_rsi=min_rsi,
        max_rsi=max_rsi,
        trend=trend,
        min_change_pct=min_change_pct,
        max_change_pct=max_change_pct,
    )
