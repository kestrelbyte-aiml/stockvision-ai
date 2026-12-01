"""Pydantic schemas for AI stock forecasting (RF, XGBoost, LSTM)."""

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.db.models import ExchangeCode, ForecastModelType


class ForecastRequest(BaseModel):
    """Request to train/evaluate and forecast future closing prices."""

    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode = ExchangeCode.NSE
    model_selection: Literal["ALL", "RANDOM_FOREST", "XGBOOST", "LSTM"] = "ALL"
    horizon_days: int = Field(default=7, ge=1, le=14)


class ForecastPoint(BaseModel):
    """Single future forecast point with 95% empirical confidence bounds."""

    step: int
    time: int
    date_str: str
    predicted_price: float
    lower_bound: float
    upper_bound: float


class BacktestPoint(BaseModel):
    """Out-of-sample chronological validation point."""

    time: int
    actual_price: float
    predicted_price: float


class FeatureImportanceItem(BaseModel):
    """Normalized feature contribution score."""

    feature: str
    importance: float


class ForecastMetrics(BaseModel):
    """Walk-forward holdout evaluation metrics."""

    rmse: float
    mae: float
    mape: float
    directional_accuracy: float
    train_samples: int
    test_samples: int


class ModelForecastResult(BaseModel):
    """Forecast output and evaluation summary for a single ML model."""

    run_id: str
    model_type: ForecastModelType
    metrics: ForecastMetrics
    predictions: List[ForecastPoint]
    backtest_series: List[BacktestPoint]
    feature_importances: List[FeatureImportanceItem] = []
    projected_end_price: float
    projected_change_pct: float
    signal_bias: str


class ForecastComparisonResponse(BaseModel):
    """Complete forecasting comparison bundle returned to the AI Lab UI."""

    symbol: str
    exchange: ExchangeCode
    provider_symbol: str
    currency: str
    last_close: float
    last_bar_time: int
    horizon_days: int
    source: str
    feed_type: str
    disclaimer: str
    recent_history: List[Dict[str, float | int]]
    models: List[ModelForecastResult]


class SavedForecastRunSummary(BaseModel):
    """Historical persisted forecast run metadata."""

    id: str
    symbol: str
    exchange: ExchangeCode
    timeframe: str
    horizon_days: int
    model_type: ForecastModelType
    metrics: dict
    created_at: datetime
