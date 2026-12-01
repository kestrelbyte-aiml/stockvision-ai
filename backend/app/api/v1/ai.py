"""AI price forecasting routes (Random Forest, XGBoost, LSTM)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, User
from app.db.session import get_db_session
from app.schemas.forecasting import (
    ForecastComparisonResponse,
    ForecastRequest,
    SavedForecastRunSummary,
)
from app.services.forecasting.forecaster import (
    generate_forecast_comparison,
    list_forecast_runs,
)

router = APIRouter(prefix="/ai", tags=["AI Forecasting Lab"])


@router.post("/forecast", response_model=ForecastComparisonResponse)
async def run_ai_forecast(
    payload: ForecastRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ForecastComparisonResponse:
    """Train/evaluate selected ML models on verified OHLCV and forecast future prices."""
    return await generate_forecast_comparison(db, payload)


@router.get("/history", response_model=List[SavedForecastRunSummary])
async def get_forecast_history(
    symbol: Optional[str] = Query(default=None, max_length=30),
    exchange: Optional[ExchangeCode] = Query(default=None),
    limit: int = Query(default=15, ge=1, le=50),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[SavedForecastRunSummary]:
    """List recently persisted AI forecast runs and evaluation metrics."""
    return await list_forecast_runs(db, symbol=symbol, exchange=exchange, limit=limit)
