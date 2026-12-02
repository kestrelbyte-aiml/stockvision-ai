"""System health and architecture status routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.schemas.system import HealthResponse, PhaseStatus, SystemInfoResponse

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    settings: Settings = Depends(get_settings),
    db: AsyncSession = Depends(get_db_session),
) -> HealthResponse:
    """Verify API responsiveness and live database connectivity."""
    db_connected = False
    try:
        await db.execute(text("SELECT 1"))
        db_connected = True
    except Exception:
        db_connected = False

    return HealthResponse(
        status="ok" if db_connected else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_backend=settings.database_backend,
        database_connected=db_connected,
        timestamp_utc=datetime.now(timezone.utc),
    )


@router.get("/system/info", response_model=SystemInfoResponse)
async def system_info(settings: Settings = Depends(get_settings)) -> SystemInfoResponse:
    """Return platform roadmap status and data-integrity guarantees."""
    return SystemInfoResponse(
        app_name=settings.app_name,
        current_phase=8,
        data_integrity_policy=(
            "Strict provenance enforced: no simulated prices presented as real market data."
        ),
        supported_markets=["NSE", "BSE", "NASDAQ", "NYSE", "FOREX"],
        planned_models=["LSTM", "RANDOM_FOREST", "XGBOOST"],
        phases=[
            PhaseStatus(phase=1, name="Project Scaffolding & Core Infrastructure", status="completed"),
            PhaseStatus(phase=2, name="Authentication & Account Isolation", status="completed"),
            PhaseStatus(phase=3, name="Market Data Engine & Interactive Charts", status="completed"),
            PhaseStatus(phase=4, name="Watchlists, Screener & News Sentiment", status="completed"),
            PhaseStatus(phase=5, name="Demo Trading Engine (₹10L) & Risk", status="completed"),
            PhaseStatus(phase=6, name="AI Forecasting Lab (RF, XGBoost, LSTM)", status="completed"),
            PhaseStatus(phase=7, name="Live Broker Integration & Guardrails", status="completed"),
            PhaseStatus(phase=8, name="End-to-End Hardening & Polish", status="completed"),
        ],
    )
