"""AI price forecasting, Prediction Accountability, and Explainable AI / Stock DNA routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, User
from app.db.session import get_db_session
from app.schemas.forecasting import (
    ForecastComparisonResponse,
    ForecastRequest,
    PredictionAccountabilityResponse,
    SavedForecastRunSummary,
)
from app.services.forecasting.dna import build_stock_dna_and_xai
from app.services.forecasting.forecaster import (
    evaluate_due_forecasts,
    generate_forecast_comparison,
    get_prediction_accountability,
    list_forecast_runs,
)
from app.services.market_data.provider import MarketDataUnavailableError
from app.services.news.news_service import fetch_market_news_sentiment

router = APIRouter(prefix="/ai", tags=["AI Forecasting Lab"])


@router.post("/forecast", response_model=ForecastComparisonResponse)
async def run_ai_forecast(
    payload: ForecastRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ForecastComparisonResponse:
    """Train/evaluate selected ML & ARIMA models on verified OHLCV and forecast future prices."""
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


@router.get("/accountability", response_model=PredictionAccountabilityResponse)
async def get_ai_accountability(
    symbol: Optional[str] = Query(default=None, max_length=30),
    evaluate_now: bool = Query(default=True),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> PredictionAccountabilityResponse:
    """Return Model Comparison Leaderboard, Best-by-Stock/Horizon, and Forecast Accountability ledger."""
    return await get_prediction_accountability(db, symbol=symbol, evaluate_now=evaluate_now)


@router.post("/evaluate", response_model=dict)
async def trigger_forecast_evaluation(
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Evaluate all mature PENDING predictions against actual realized market close prices."""
    updated = await evaluate_due_forecasts(db)
    return {"evaluated_count": updated}


@router.get("/dna/{exchange}/{symbol}", response_model=dict)
async def get_stock_dna_profile(
    exchange: ExchangeCode,
    symbol: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Return Explainable AI factor breakdown and quantitative Stock DNA profile."""
    news_items: List[dict] = []
    try:
        news_resp = await fetch_market_news_sentiment(db, symbol=symbol, exchange=exchange, limit=6)
        news_items = [a.model_dump() for a in news_resp.articles]
    except Exception:
        news_items = []

    try:
        return await build_stock_dna_and_xai(symbol=symbol, exchange=exchange, news_items=news_items)
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
