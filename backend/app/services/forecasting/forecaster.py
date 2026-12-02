"""Orchestration service for AI forecasting, comparison, and persistence."""

import asyncio
from typing import List, Optional

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ExchangeCode, ForecastModelType, ForecastRun
from app.schemas.forecasting import (
    ForecastComparisonResponse,
    ForecastRequest,
    ModelForecastResult,
    SavedForecastRunSummary,
)
from app.services.forecasting.models import (
    train_and_forecast_lstm,
    train_and_forecast_random_forest,
    train_and_forecast_xgboost,
)
from app.services.market_data.catalog import clean_canonical_symbol
from app.services.market_data.provider import (
    MarketDataUnavailableError,
    market_data_provider,
)

FORECAST_DISCLAIMER = (
    "Probabilistic ML projections derived from verified historical OHLCV data; "
    "for educational & analytical decision support only, not financial advice."
)


async def generate_forecast_comparison(
    db: AsyncSession, payload: ForecastRequest
) -> ForecastComparisonResponse:
    """Fetch verified 2Y daily candles, train selected ML models, and persist runs."""
    clean_symbol = clean_canonical_symbol(payload.symbol, payload.exchange)

    try:
        hist = await market_data_provider.get_historical_candles(
            symbol=clean_symbol,
            exchange=payload.exchange,
            interval="1d",
            period="2y",
            indicators=set(),
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if len(hist.candles) < 120:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient verified historical bars ({len(hist.candles)}) for "
                f"{hist.provider_symbol}. At least 120 daily bars are required."
            ),
        )

    raw_df = pd.DataFrame(
        [
            {
                "time": c.time,
                "Open": c.open,
                "High": c.high,
                "Low": c.low,
                "Close": c.close,
                "Volume": c.volume,
            }
            for c in hist.candles
        ]
    )

    runners = []
    if payload.model_selection in ("ALL", "RANDOM_FOREST"):
        runners.append(
            asyncio.to_thread(
                train_and_forecast_random_forest, raw_df, payload.horizon_days
            )
        )
    if payload.model_selection in ("ALL", "XGBOOST"):
        runners.append(
            asyncio.to_thread(
                train_and_forecast_xgboost, raw_df, payload.horizon_days
            )
        )
    if payload.model_selection in ("ALL", "LSTM"):
        runners.append(
            asyncio.to_thread(
                train_and_forecast_lstm, raw_df, payload.horizon_days
            )
        )

    results: List[ModelForecastResult] = list(await asyncio.gather(*runners))

    for res in results:
        db.add(
            ForecastRun(
                id=res.run_id,
                symbol=hist.symbol,
                exchange=hist.exchange,
                timeframe="1d",
                horizon_days=payload.horizon_days,
                model_type=res.model_type,
                metrics_json=res.metrics.model_dump(),
                predictions_json={
                    "projected_end_price": res.projected_end_price,
                    "projected_change_pct": res.projected_change_pct,
                    "signal_bias": res.signal_bias,
                    "predictions": [p.model_dump() for p in res.predictions],
                },
            )
        )
    await db.commit()

    recent_history = [
        {
            "time": c.time,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
        }
        for c in hist.candles[-90:]
    ]

    last_bar = hist.candles[-1]
    return ForecastComparisonResponse(
        symbol=hist.symbol,
        exchange=hist.exchange,
        provider_symbol=hist.provider_symbol,
        currency=hist.currency,
        last_close=last_bar.close,
        last_bar_time=last_bar.time,
        horizon_days=payload.horizon_days,
        source=hist.source,
        feed_type=hist.feed_type,
        disclaimer=FORECAST_DISCLAIMER,
        recent_history=recent_history,
        models=results,
    )


async def list_forecast_runs(
    db: AsyncSession,
    symbol: Optional[str] = None,
    exchange: Optional[ExchangeCode] = None,
    limit: int = 15,
) -> List[SavedForecastRunSummary]:
    """Retrieve persisted forecast runs ordered newest-first."""
    stmt = select(ForecastRun).order_by(ForecastRun.created_at.desc()).limit(limit)
    if symbol:
        clean = symbol.strip().upper().removesuffix(".NS").removesuffix(".BO")
        stmt = stmt.where(ForecastRun.symbol == clean)
    if exchange:
        stmt = stmt.where(ForecastRun.exchange == exchange)

    res = await db.execute(stmt)
    return [
        SavedForecastRunSummary(
            id=row.id,
            symbol=row.symbol,
            exchange=row.exchange,
            timeframe=row.timeframe,
            horizon_days=row.horizon_days,
            model_type=row.model_type,
            metrics=row.metrics_json,
            created_at=row.created_at,
        )
        for row in res.scalars().all()
    ]
