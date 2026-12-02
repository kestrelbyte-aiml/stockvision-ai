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
    sector: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=40),
    min_rsi: Optional[float] = Query(default=None, ge=0, le=100),
    max_rsi: Optional[float] = Query(default=None, ge=0, le=100),
    trend: Optional[str] = Query(default="ALL"),
    min_change_pct: Optional[float] = Query(default=None),
    max_change_pct: Optional[float] = Query(default=None),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_volume: Optional[int] = Query(default=None, ge=0),
    sort_by: str = Query(default="abs_change"),
    sort_dir: str = Query(default="desc"),
    _current_user: User = Depends(get_current_user),
) -> ScreenerResponse:
    """Filter stocks, indices, crypto, and forex using verified OHLCV indicators."""
    return await run_stock_screener(
        region=region,
        exchange=exchange,
        sector=sector,
        search=search,
        min_rsi=min_rsi,
        max_rsi=max_rsi,
        trend=trend,
        min_change_pct=min_change_pct,
        max_change_pct=max_change_pct,
        min_price=min_price,
        max_price=max_price,
        min_volume=min_volume,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
