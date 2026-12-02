"""Pydantic schemas for AI stock forecasting (RF, XGBoost, LSTM, ARIMA) and Accountability."""

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.db.models import ExchangeCode, ForecastModelType


class ForecastRequest(BaseModel):
    """Request to train/evaluate and forecast future closing prices."""

    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode = ExchangeCode.NSE
    model_selection: Literal["ALL", "RANDOM_FOREST", "XGBOOST", "LSTM", "ARIMA"] = "ALL"
    horizon_days: int = Field(default=7, ge=1, le=30)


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
    """Forecast output and evaluation summary for a single ML/statistical model."""

    run_id: str
    model_type: ForecastModelType
    model_version: str = "v2.0"
    metrics: ForecastMetrics
    predictions: List[ForecastPoint]
    backtest_series: List[BacktestPoint]
    feature_importances: List[FeatureImportanceItem] = []
    projected_end_price: float
    projected_change_pct: float
    bullish_probability: float = 50.0
    bearish_probability: float = 50.0
    volatility_estimate: float = 0.0
    training_period_start: Optional[str] = None
    testing_period_end: Optional[str] = None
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


class ForecastEvaluationItem(BaseModel):
    """Accountability record comparing stored forecast vs realized market price."""

    id: str
    forecast_run_id: str
    symbol: str
    exchange: str
    model_type: str
    model_version: str
    horizon_days: int
    forecast_timestamp: datetime
    target_date: datetime
    reference_price: float
    predicted_price: float
    lower_bound: float
    upper_bound: float
    actual_price: Optional[float] = None
    abs_error: Optional[float] = None
    pct_error: Optional[float] = None
    direction_correct: Optional[bool] = None
    status: str
    evaluated_at: Optional[datetime] = None


class ModelLeaderboardRow(BaseModel):
    """Aggregated out-of-sample model performance across recorded forecast runs."""

    model_type: str
    total_runs: int
    evaluated_runs: int
    pending_runs: int
    avg_mae: Optional[float] = None
    avg_rmse: Optional[float] = None
    avg_mape: Optional[float] = None
    avg_directional_accuracy: Optional[float] = None
    realized_hit_rate_pct: Optional[float] = None


class BestModelBySlice(BaseModel):
    """Top-performing model for a stock or forecast horizon."""

    slice_key: str
    best_model: str
    avg_mape: float
    directional_accuracy: float
    run_count: int


class PredictionAccountabilityResponse(BaseModel):
    """Model comparison leaderboard, best-by-stock/horizon, and accountability history."""

    leaderboard: List[ModelLeaderboardRow]
    best_by_stock: List[BestModelBySlice]
    best_by_horizon: List[BestModelBySlice]
    evaluations: List[ForecastEvaluationItem]
