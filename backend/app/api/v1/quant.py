"""Quantitative Lab, Portfolio Risk, Monte Carlo, Optimization, Backtesting, Market Twin & Assistant routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import BacktestRun, ExchangeCode, User
from app.db.session import get_db_session
from app.services.quant.quant_service import (
    analyze_portfolio_risk,
    answer_research_query,
    get_market_replay_session,
    optimize_portfolio,
    run_market_twin_simulation,
    run_monte_carlo_simulation,
    run_strategy_backtest,
)

router = APIRouter(prefix="/quant", tags=["Quantitative Lab & Assistant"])


class HoldingInput(BaseModel):
    symbol: str
    exchange: ExchangeCode = ExchangeCode.NSE
    value: float = Field(default=10000.0, gt=0)


class RiskAnalysisRequest(BaseModel):
    portfolio_id: Optional[str] = None
    holdings: Optional[List[HoldingInput]] = None
    benchmark_symbol: str = "NIFTY50"


class MonteCarloRequest(BaseModel):
    symbol: str
    exchange: ExchangeCode = ExchangeCode.NSE
    initial_capital: float = Field(default=100000.0, gt=0)
    horizon_days: int = Field(default=90, ge=5, le=252)
    num_simulations: int = Field(default=500, ge=50, le=2000)


class OptimizeAssetInput(BaseModel):
    symbol: str
    exchange: ExchangeCode = ExchangeCode.NSE


class PortfolioOptimizeRequest(BaseModel):
    assets: List[OptimizeAssetInput]
    risk_free_rate_pct: float = Field(default=6.0, ge=0.0, le=15.0)


class BacktestRequest(BaseModel):
    symbol: str
    exchange: ExchangeCode = ExchangeCode.NSE
    strategy: str = "MA_CROSSOVER"
    period: str = "2y"
    initial_capital: float = Field(default=100000.0, gt=0)
    commission_bps: float = Field(default=10.0, ge=0.0, le=200.0)
    fast_window: int = Field(default=20, ge=3, le=100)
    slow_window: int = Field(default=50, ge=5, le=200)
    rsi_oversold: float = Field(default=30.0, ge=5.0, le=45.0)
    rsi_overbought: float = Field(default=70.0, ge=55.0, le=95.0)


class MarketTwinRequest(BaseModel):
    scenario: str = "MARKET_CRASH_15"
    portfolio_id: Optional[str] = None
    holdings: Optional[List[HoldingInput]] = None
    custom_market_shock_pct: float = -10.0
    custom_usd_inr_shock_pct: float = 3.0
    custom_rate_shock_bps: float = 50.0


class AssistantQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=600)
    symbol: Optional[str] = None
    exchange: Optional[ExchangeCode] = None


@router.post("/risk-analyze", response_model=dict)
async def portfolio_risk_analyzer(
    payload: RiskAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Compute Volatility, Beta, Sharpe, Sortino, Max Drawdown, VaR, CVaR & Correlation matrix."""
    raw_holdings = [h.model_dump() for h in payload.holdings] if payload.holdings else None
    return await analyze_portfolio_risk(
        db,
        current_user,
        holdings_input=raw_holdings,
        portfolio_id=payload.portfolio_id,
        benchmark_symbol=payload.benchmark_symbol,
    )


@router.post("/monte-carlo", response_model=dict)
async def monte_carlo_simulator(
    payload: MonteCarloRequest,
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Run GBM Monte Carlo simulation calibrated on verified 1Y historical returns."""
    return await run_monte_carlo_simulation(
        symbol=payload.symbol,
        exchange=payload.exchange,
        initial_capital=payload.initial_capital,
        horizon_days=payload.horizon_days,
        num_simulations=payload.num_simulations,
    )


@router.post("/optimize", response_model=dict)
async def portfolio_optimizer(
    payload: PortfolioOptimizeRequest,
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Optimize portfolio weights across Max Sharpe, Min Volatility, Risk Parity & Efficient Frontier."""
    assets = [(a.symbol, a.exchange) for a in payload.assets]
    return await optimize_portfolio(assets, risk_free_rate_pct=payload.risk_free_rate_pct)


@router.post("/backtest", response_model=dict)
async def strategy_backtest(
    payload: BacktestRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Run causal technical strategy backtest and store metrics."""
    return await run_strategy_backtest(
        db=db,
        user=current_user,
        symbol=payload.symbol,
        exchange=payload.exchange,
        strategy=payload.strategy,
        period=payload.period,
        initial_capital=payload.initial_capital,
        commission_bps=payload.commission_bps,
        fast_window=payload.fast_window,
        slow_window=payload.slow_window,
        rsi_oversold=payload.rsi_oversold,
        rsi_overbought=payload.rsi_overbought,
    )


@router.get("/backtests", response_model=List[dict])
async def list_backtest_runs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[dict]:
    """List recent saved backtest runs for the current user."""
    res = await db.execute(
        select(BacktestRun)
        .where(BacktestRun.user_id == current_user.id)
        .order_by(desc(BacktestRun.created_at))
        .limit(20)
    )
    return [
        {
            "id": row.id,
            "symbol": row.symbol,
            "exchange": row.exchange,
            "strategy_name": row.strategy_name,
            "params": row.params_json,
            "metrics": row.metrics_json,
            "created_at": row.created_at.isoformat(),
        }
        for row in res.scalars().all()
    ]


@router.post("/market-twin", response_model=dict)
async def ai_market_twin(
    payload: MarketTwinRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Simulate portfolio shock sensitivity across macro crisis & rate scenarios."""
    raw_holdings = [h.model_dump() for h in payload.holdings] if payload.holdings else None
    return await run_market_twin_simulation(
        db=db,
        user=current_user,
        scenario=payload.scenario,
        portfolio_id=payload.portfolio_id,
        holdings_input=raw_holdings,
        custom_market_shock_pct=payload.custom_market_shock_pct,
        custom_usd_inr_shock_pct=payload.custom_usd_inr_shock_pct,
        custom_rate_shock_bps=payload.custom_rate_shock_bps,
    )


@router.get("/replay/{exchange}/{symbol}", response_model=dict)
async def market_replay_session(
    exchange: ExchangeCode,
    symbol: str,
    period: str = Query(default="6mo"),
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Provide causal historical bars for step-by-step Market Replay Studio."""
    return await get_market_replay_session(symbol=symbol, exchange=exchange, period=period)


@router.post("/assistant", response_model=dict)
async def research_assistant(
    payload: AssistantQueryRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Answer user research queries grounded strictly in verified platform data."""
    return await answer_research_query(
        db=db,
        user=current_user,
        question=payload.question,
        symbol=payload.symbol,
        exchange=payload.exchange,
    )
