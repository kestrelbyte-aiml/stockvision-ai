"""FastAPI application entrypoint for STOCKVISION AI."""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.accounts import router as accounts_router
from app.api.v1.ai import router as ai_router
from app.api.v1.alerts import router as alerts_router
from app.api.v1.auth import router as auth_router
from app.api.v1.broker import router as broker_router
from app.api.v1.charts import router as charts_router
from app.api.v1.forums import router as forums_router
from app.api.v1.health import router as health_router
from app.api.v1.journal import router as journal_router
from app.api.v1.markets import router as markets_router
from app.api.v1.news import router as news_router
from app.api.v1.portfolios import router as portfolios_router
from app.api.v1.quant import router as quant_router
from app.api.v1.risk import router as risk_router
from app.api.v1.screener import router as screener_router
from app.api.v1.trading import router as trading_router
from app.api.v1.watchlists import router as watchlists_router
from app.core.config import get_settings
from app.db.base import Base
from app.db.models import *  # noqa: F401, F403 - register ORM metadata
from app.db.session import engine
from app.ws.quotes import router as quotes_ws_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validate production secrets and initialize database tables on startup."""
    settings.validate_production_readiness()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="STOCKVISION AI — Financial Visualization, Paper/Live Trading & AI Forecasting API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Attach server processing latency header for observability."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    """Return safe JSON error responses without leaking internal stack traces."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred."},
    )

app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(accounts_router, prefix="/api/v1")
app.include_router(markets_router, prefix="/api/v1")
app.include_router(watchlists_router, prefix="/api/v1")
app.include_router(screener_router, prefix="/api/v1")
app.include_router(news_router, prefix="/api/v1")
app.include_router(trading_router, prefix="/api/v1")
app.include_router(risk_router, prefix="/api/v1")
app.include_router(ai_router, prefix="/api/v1")
app.include_router(broker_router, prefix="/api/v1")
app.include_router(forums_router, prefix="/api/v1")
app.include_router(quant_router, prefix="/api/v1")
app.include_router(alerts_router, prefix="/api/v1")
app.include_router(journal_router, prefix="/api/v1")
app.include_router(portfolios_router, prefix="/api/v1")
app.include_router(charts_router, prefix="/api/v1")
app.include_router(quotes_ws_router)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    """Basic root endpoint pointing to API docs and health route."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "health": "/api/v1/health",
        "docs": "/docs",
    }
