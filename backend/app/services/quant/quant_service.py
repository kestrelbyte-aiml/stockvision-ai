"""Institutional quantitative engine: Risk, Monte Carlo, Optimizer, Backtesting, Market Twin, Replay, Assistant."""

import asyncio
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    BacktestRun,
    ExchangeCode,
    ForecastRun,
    PortfolioGroup,
    PortfolioHolding,
    Position,
    TradingAccount,
    User,
)
from app.services.forecasting.dna import build_stock_dna_and_xai
from app.services.market_data.catalog import CURATED_INSTRUMENTS, clean_canonical_symbol, lookup_instrument_meta
from app.services.market_data.indicators import compute_indicators
from app.services.market_data.provider import MarketDataUnavailableError, market_data_provider
from app.services.news.news_service import fetch_market_news_sentiment


async def _resolve_portfolio_weights(
    db: AsyncSession,
    user: User,
    holdings_input: Optional[List[dict]] = None,
    portfolio_id: Optional[str] = None,
) -> Tuple[List[Tuple[str, ExchangeCode, float, float]], str]:
    """Return list of (symbol, exchange, weight, notional_value) and base currency."""
    raw_items: List[Tuple[str, ExchangeCode, float]] = []
    currency = "INR"

    if portfolio_id:
        res = await db.execute(
            select(PortfolioGroup).where(
                PortfolioGroup.id == portfolio_id, PortfolioGroup.user_id == user.id
            )
        )
        pg = res.scalar_one_or_none()
        if not pg:
            raise HTTPException(status_code=404, detail="Portfolio not found.")
        currency = pg.currency
        h_res = await db.execute(
            select(PortfolioHolding).where(PortfolioHolding.portfolio_id == pg.id)
        )
        for h in h_res.scalars().all():
            ex = ExchangeCode(h.exchange)
            raw_items.append((h.symbol, ex, float(h.quantity) * float(h.avg_price)))
    elif holdings_input:
        for h in holdings_input:
            raw_ex = h.get("exchange", ExchangeCode.NSE)
            ex = (
                raw_ex
                if isinstance(raw_ex, ExchangeCode)
                else ExchangeCode(str(raw_ex).upper())
            )
            sym = clean_canonical_symbol(str(h["symbol"]), ex)
            val = float(h.get("value") or h.get("weight") or 1.0)
            if val > 0:
                raw_items.append((sym, ex, val))
    else:
        # Use user's active account positions if present; otherwise prompt explicitly
        if user.active_account_id:
            acc_res = await db.execute(
                select(TradingAccount).where(TradingAccount.id == user.active_account_id)
            )
            acc = acc_res.scalar_one_or_none()
            if acc:
                currency = acc.currency
                pos_res = await db.execute(
                    select(Position).where(Position.account_id == acc.id, Position.quantity > 0)
                )
                for p in pos_res.scalars().all():
                    raw_items.append((p.symbol, p.exchange, float(p.quantity) * float(p.avg_entry_price)))

    if not raw_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active holdings provided or present in your selected account/portfolio.",
        )

    total = sum(v for _, _, v in raw_items)
    if total <= 0:
        raise HTTPException(status_code=400, detail="Portfolio holdings must have positive value.")

    normalized = [(s, e, round(v / total, 6), round(v, 2)) for s, e, v in raw_items]
    return normalized, currency


async def _aligned_return_matrix(
    assets: List[Tuple[str, ExchangeCode]], period: str = "1y"
) -> pd.DataFrame:
    """Fetch verified daily closes and align percentage return columns."""
    async def _one(sym: str, ex: ExchangeCode) -> Tuple[str, pd.Series]:
        hist = await market_data_provider.get_historical_candles(
            sym, ex, interval="1d", period=period, indicators=set()
        )
        s = pd.Series(
            [c.close for c in hist.candles],
            index=[datetime.fromtimestamp(c.time, tz=timezone.utc).date() for c in hist.candles],
            name=f"{sym}:{ex.value}",
            dtype=float,
        )
        s = s[~s.index.duplicated(keep="last")].pct_change().dropna()
        return f"{sym}:{ex.value}", s

    results = await asyncio.gather(*(_one(s, e) for s, e in assets))
    frame = pd.DataFrame({name: series for name, series in results}).dropna()
    if len(frame) < 20:
        raise HTTPException(
            status_code=400,
            detail="Insufficient overlapping trading days across selected instruments for covariance analysis.",
        )
    return frame


async def analyze_portfolio_risk(
    db: AsyncSession,
    user: User,
    holdings_input: Optional[List[dict]] = None,
    portfolio_id: Optional[str] = None,
    benchmark_symbol: str = "NIFTY50",
) -> Dict[str, Any]:
    """Compute portfolio Volatility, Beta, Sharpe, Sortino, Max Drawdown, VaR, CVaR & Correlation."""
    weighted_assets, currency = await _resolve_portfolio_weights(
        db, user, holdings_input=holdings_input, portfolio_id=portfolio_id
    )
    asset_pairs = [(s, e) for s, e, _, _ in weighted_assets]
    weights = np.array([w for _, _, w, _ in weighted_assets], dtype=float)
    weights = weights / weights.sum()
    total_capital = sum(v for _, _, _, v in weighted_assets)

    try:
        ret_df = await _aligned_return_matrix(asset_pairs, period="1y")
        bench_hist = await market_data_provider.get_historical_candles(
            benchmark_symbol, ExchangeCode.INDEX, interval="1d", period="1y", indicators=set()
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    bench_series = pd.Series(
        [c.close for c in bench_hist.candles],
        index=[datetime.fromtimestamp(c.time, tz=timezone.utc).date() for c in bench_hist.candles],
        dtype=float,
    )
    bench_series = bench_series[~bench_series.index.duplicated(keep="last")].pct_change().dropna()

    joined = ret_df.join(bench_series.rename("__BENCH__"), how="inner").dropna()
    if len(joined) < 15:
        joined = ret_df.copy()
        bench_rets = None
    else:
        bench_rets = joined["__BENCH__"].to_numpy(dtype=float)

    asset_cols = [f"{s}:{e.value}" for s, e in asset_pairs]
    port_rets = (joined[asset_cols].to_numpy(dtype=float) @ weights).astype(float)

    rf_annual = 0.065 if currency == "INR" else 0.045
    daily_std = float(np.std(port_rets, ddof=1))
    ann_vol = daily_std * np.sqrt(252)
    mean_daily = float(np.mean(port_rets))
    ann_ret = mean_daily * 252

    sharpe = (ann_ret - rf_annual) / max(ann_vol, 1e-6)
    downside = port_rets[port_rets < 0]
    downside_dev = float(np.sqrt(np.mean(downside**2)) * np.sqrt(252)) if len(downside) > 0 else ann_vol
    sortino = (ann_ret - rf_annual) / max(downside_dev, 1e-6)

    cum = np.cumprod(1.0 + port_rets)
    peak = np.maximum.accumulate(cum)
    dd = (cum / peak) - 1.0
    max_dd = float(np.min(dd))

    # Historical 95% & 99% 1-day VaR and CVaR (positive loss %)
    var_95_pct = float(-np.percentile(port_rets, 5) * 100.0)
    var_99_pct = float(-np.percentile(port_rets, 1) * 100.0)
    tail_5 = port_rets[port_rets <= np.percentile(port_rets, 5)]
    cvar_95_pct = float(-np.mean(tail_5) * 100.0) if len(tail_5) > 0 else var_95_pct

    beta: Optional[float] = None
    if bench_rets is not None and np.var(bench_rets) > 1e-12:
        beta = round(float(np.cov(port_rets, bench_rets)[0, 1] / np.var(bench_rets)), 3)

    corr_matrix = ret_df.corr().round(3)

    return {
        "as_of_utc": datetime.now(timezone.utc).isoformat(),
        "observations": int(len(port_rets)),
        "currency": currency,
        "total_value": round(total_capital, 2),
        "benchmark_symbol": benchmark_symbol,
        "metrics": {
            "annualized_return_pct": round(ann_ret * 100.0, 2),
            "daily_volatility_pct": round(daily_std * 100.0, 3),
            "annualized_volatility_pct": round(ann_vol * 100.0, 2),
            "beta": beta,
            "sharpe_ratio": round(sharpe, 3),
            "sortino_ratio": round(sortino, 3),
            "max_drawdown_pct": round(max_dd * 100.0, 2),
            "var_95_daily_pct": round(var_95_pct, 2),
            "var_99_daily_pct": round(var_99_pct, 2),
            "cvar_95_daily_pct": round(cvar_95_pct, 2),
            "var_95_amount": round(total_capital * (var_95_pct / 100.0), 2),
            "cvar_95_amount": round(total_capital * (cvar_95_pct / 100.0), 2),
            "risk_free_rate_pct": round(rf_annual * 100.0, 2),
        },
        "weights": [
            {"asset": f"{s}:{e.value}", "weight_pct": round(w * 100.0, 2), "value": v}
            for s, e, w, v in weighted_assets
        ],
        "correlation_labels": list(corr_matrix.columns),
        "correlation_matrix": corr_matrix.to_numpy().tolist(),
    }


async def run_monte_carlo_simulation(
    symbol: str,
    exchange: ExchangeCode,
    initial_capital: float = 100000.0,
    horizon_days: int = 90,
    num_simulations: int = 500,
) -> Dict[str, Any]:
    """Run Geometric Brownian Motion simulation parameterized by verified 1Y log returns."""
    clean = clean_canonical_symbol(symbol, exchange)
    try:
        hist = await market_data_provider.get_historical_candles(
            clean, exchange, interval="1d", period="1y", indicators=set()
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    closes = np.array([c.close for c in hist.candles], dtype=float)
    if len(closes) < 30:
        raise HTTPException(status_code=400, detail="Insufficient verified bars for simulation.")

    log_rets = np.diff(np.log(np.maximum(closes, 1e-6)))
    mu = float(np.mean(log_rets))
    sigma = float(np.std(log_rets, ddof=1))

    rng = np.random.default_rng(42)
    z = rng.standard_normal((num_simulations, horizon_days))
    drift = mu - 0.5 * sigma * sigma
    daily_steps = np.exp(drift + sigma * z)

    paths = np.zeros((num_simulations, horizon_days + 1), dtype=float)
    paths[:, 0] = initial_capital
    paths[:, 1:] = initial_capital * np.cumprod(daily_steps, axis=1)

    percentile_timeline = []
    for day in range(horizon_days + 1):
        col = paths[:, day]
        percentile_timeline.append(
            {
                "day": day,
                "p5": round(float(np.percentile(col, 5)), 2),
                "p25": round(float(np.percentile(col, 25)), 2),
                "median": round(float(np.percentile(col, 50)), 2),
                "p75": round(float(np.percentile(col, 75)), 2),
                "p95": round(float(np.percentile(col, 95)), 2),
            }
        )

    terminal = paths[:, -1]
    prob_profit = float(np.mean(terminal > initial_capital) * 100.0)
    max_dds = np.min((paths / np.maximum.accumulate(paths, axis=1)) - 1.0, axis=1)
    prob_10pct_dd = float(np.mean(max_dds <= -0.10) * 100.0)

    hist_counts, bin_edges = np.histogram(terminal, bins=12)
    distribution = [
        {
            "bucket": f"{round(float(bin_edges[i]), 0):,.0f}-{round(float(bin_edges[i + 1]), 0):,.0f}",
            "count": int(hist_counts[i]),
        }
        for i in range(len(hist_counts))
    ]

    return {
        "symbol": hist.symbol,
        "exchange": hist.exchange.value,
        "currency": hist.currency,
        "last_price": float(closes[-1]),
        "initial_capital": initial_capital,
        "horizon_days": horizon_days,
        "num_simulations": num_simulations,
        "empirical_daily_drift_pct": round(mu * 100.0, 4),
        "empirical_annual_vol_pct": round(sigma * np.sqrt(252) * 100.0, 2),
        "summary": {
            "median_terminal": round(float(np.percentile(terminal, 50)), 2),
            "p5_worst_case": round(float(np.percentile(terminal, 5)), 2),
            "p95_best_case": round(float(np.percentile(terminal, 95)), 2),
            "probability_of_profit_pct": round(prob_profit, 1),
            "probability_10pct_drawdown_pct": round(prob_10pct_dd, 1),
        },
        "fan_series": percentile_timeline,
        "terminal_distribution": distribution,
    }


async def optimize_portfolio(
    assets: List[Tuple[str, ExchangeCode]],
    risk_free_rate_pct: float = 6.0,
) -> Dict[str, Any]:
    """Compute Minimum Volatility, Max Sharpe, Risk Parity & Efficient Frontier via SLSQP."""
    from scipy.optimize import minimize

    if len(assets) < 2 or len(assets) > 10:
        raise HTTPException(status_code=400, detail="Select between 2 and 10 assets to optimize.")

    try:
        ret_df = await _aligned_return_matrix(assets, period="1y")
    except MarketDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    labels = list(ret_df.columns)
    n = len(labels)
    mu = ret_df.mean().to_numpy(dtype=float) * 252.0
    cov = ret_df.cov().to_numpy(dtype=float) * 252.0
    rf = risk_free_rate_pct / 100.0

    bounds = tuple((0.0, 1.0) for _ in range(n))
    sum_constraint = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}
    w0 = np.array([1.0 / n] * n)

    def _stats(w: np.ndarray) -> Tuple[float, float, float]:
        r = float(np.dot(w, mu))
        v = float(np.sqrt(max(float(w.T @ cov @ w), 1e-12)))
        s = (r - rf) / max(v, 1e-6)
        return r, v, s

    # 1. Min Volatility
    res_min_vol = minimize(lambda w: float(w.T @ cov @ w), w0, method="SLSQP", bounds=bounds, constraints=[sum_constraint])
    w_min_vol = res_min_vol.x

    # 2. Max Sharpe
    res_max_sharpe = minimize(lambda w: -_stats(w)[2], w0, method="SLSQP", bounds=bounds, constraints=[sum_constraint])
    w_max_sharpe = res_max_sharpe.x

    # 3. Equal Risk Contribution (Risk Parity)
    def _risk_parity_obj(w: np.ndarray) -> float:
        port_var = max(float(w.T @ cov @ w), 1e-12)
        mrc = cov @ w
        rc = w * mrc / np.sqrt(port_var)
        target = np.mean(rc)
        return float(np.sum((rc - target) ** 2))

    res_rp = minimize(_risk_parity_obj, w0, method="SLSQP", bounds=bounds, constraints=[sum_constraint])
    w_rp = res_rp.x

    # 4. Efficient Frontier (10 points)
    r_min, _, _ = _stats(w_min_vol)
    r_max = float(np.max(mu))
    frontier = []
    for tgt in np.linspace(r_min, r_max, 10):
        cons = [sum_constraint, {"type": "eq", "fun": lambda w, t=tgt: float(np.dot(w, mu)) - t}]
        rf_opt = minimize(lambda w: float(w.T @ cov @ w), w0, method="SLSQP", bounds=bounds, constraints=cons)
        if rf_opt.success:
            fr, fv, fs = _stats(rf_opt.x)
            frontier.append(
                {
                    "expected_return_pct": round(fr * 100.0, 2),
                    "volatility_pct": round(fv * 100.0, 2),
                    "sharpe_ratio": round(fs, 3),
                }
            )

    def _pack(name: str, w: np.ndarray) -> Dict[str, Any]:
        r, v, s = _stats(w)
        return {
            "strategy": name,
            "expected_return_pct": round(r * 100.0, 2),
            "annual_volatility_pct": round(v * 100.0, 2),
            "sharpe_ratio": round(s, 3),
            "allocations": [
                {"asset": lbl, "weight_pct": round(float(wt * 100.0), 2)}
                for lbl, wt in zip(labels, w)
            ],
        }

    return {
        "observations": int(len(ret_df)),
        "assets": labels,
        "risk_free_rate_pct": risk_free_rate_pct,
        "portfolios": [
            _pack("MAX_SHARPE", w_max_sharpe),
            _pack("MIN_VOLATILITY", w_min_vol),
            _pack("RISK_PARITY", w_rp),
            _pack("EQUAL_WEIGHT", w0),
        ],
        "efficient_frontier": frontier,
    }


async def run_strategy_backtest(
    db: AsyncSession,
    user: User,
    symbol: str,
    exchange: ExchangeCode,
    strategy: str = "MA_CROSSOVER",
    period: str = "2y",
    initial_capital: float = 100000.0,
    commission_bps: float = 10.0,
    fast_window: int = 20,
    slow_window: int = 50,
    rsi_oversold: float = 30.0,
    rsi_overbought: float = 70.0,
) -> Dict[str, Any]:
    """Run leak-free chronological technical strategy backtest on verified historical daily bars."""
    clean = clean_canonical_symbol(symbol, exchange)
    try:
        hist = await market_data_provider.get_historical_candles(
            clean, exchange, interval="1d", period=period
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    df = pd.DataFrame([c.model_dump() for c in hist.candles])
    if len(df) < 60:
        raise HTTPException(status_code=400, detail="At least 60 verified candles required for backtesting.")

    closes = df["close"].astype(float)
    times = df["time"].astype(int).tolist()
    ind_df = df.rename(columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"})
    bundle = compute_indicators(ind_df)

    sig = pd.Series(0, index=df.index, dtype=int)
    strat_u = strategy.upper()

    if strat_u == "MA_CROSSOVER":
        fast = closes.rolling(fast_window).mean()
        slow = closes.rolling(slow_window).mean()
        sig = (fast > slow).astype(int)
    elif strat_u == "RSI_MEAN_REVERSION":
        rsi_vals = pd.Series([p.value if p.value is not None else np.nan for p in bundle.rsi14], index=df.index)
        state = 0
        out = []
        for rv in rsi_vals:
            if not np.isnan(rv):
                if state == 0 and rv <= rsi_oversold:
                    state = 1
                elif state == 1 and rv >= rsi_overbought:
                    state = 0
            out.append(state)
        sig = pd.Series(out, index=df.index, dtype=int)
    elif strat_u == "MACD_SIGNAL":
        macd_line = pd.Series([p.macd if p.macd is not None else np.nan for p in bundle.macd], index=df.index)
        sig_line = pd.Series([p.signal if p.signal is not None else np.nan for p in bundle.macd], index=df.index)
        sig = (macd_line > sig_line).fillna(False).astype(int)
    elif strat_u == "BOLLINGER_BREAKOUT":
        bb_low = pd.Series([p.lower if p.lower is not None else np.nan for p in bundle.bollinger], index=df.index)
        bb_up = pd.Series([p.upper if p.upper is not None else np.nan for p in bundle.bollinger], index=df.index)
        state = 0
        out = []
        for c_val, lo, up in zip(closes, bb_low, bb_up):
            if not np.isnan(lo) and not np.isnan(up):
                if state == 0 and c_val <= lo:
                    state = 1
                elif state == 1 and c_val >= up:
                    state = 0
            out.append(state)
        sig = pd.Series(out, index=df.index, dtype=int)
    else:
        strat_u = "BUY_AND_HOLD"
        sig = pd.Series(1, index=df.index, dtype=int)

    # Strictly causal: signal from close t applies to return from t -> t+1
    pos = sig.shift(1).fillna(0).astype(float)
    asset_ret = closes.pct_change().fillna(0.0)
    turnover = pos.diff().abs().fillna(0.0)
    fee_drag = turnover * (commission_bps / 10000.0)
    strat_ret = (pos * asset_ret) - fee_drag

    strat_eq = initial_capital * (1.0 + strat_ret).cumprod()
    bh_eq = initial_capital * (1.0 + asset_ret).cumprod()

    # Extract discrete closed trades
    trades: List[dict] = []
    in_trade = False
    entry_idx = 0
    entry_px = 0.0
    for i in range(1, len(df)):
        prev_p = pos.iloc[i - 1]
        cur_p = pos.iloc[i]
        if prev_p == 0 and cur_p == 1:
            in_trade = True
            entry_idx = i
            entry_px = float(closes.iloc[i - 1])
        elif in_trade and cur_p == 0:
            exit_px = float(closes.iloc[i])
            pnl_pct = ((exit_px / max(entry_px, 1e-6)) - 1.0) * 100.0 - (2.0 * commission_bps / 100.0)
            trades.append(
                {
                    "entry_date": datetime.fromtimestamp(times[entry_idx], tz=timezone.utc).strftime("%Y-%m-%d"),
                    "exit_date": datetime.fromtimestamp(times[i], tz=timezone.utc).strftime("%Y-%m-%d"),
                    "entry_price": round(entry_px, 2),
                    "exit_price": round(exit_px, 2),
                    "return_pct": round(pnl_pct, 2),
                }
            )
            in_trade = False

    n_years = max(len(df) / 252.0, 0.1)
    total_ret = ((float(strat_eq.iloc[-1]) / initial_capital) - 1.0) * 100.0
    bh_ret = ((float(bh_eq.iloc[-1]) / initial_capital) - 1.0) * 100.0
    cagr = ((float(strat_eq.iloc[-1]) / initial_capital) ** (1.0 / n_years) - 1.0) * 100.0

    std_s = float(strat_ret.std(ddof=1))
    sharpe = ((float(strat_ret.mean()) * 252.0) - 0.06) / max(std_s * np.sqrt(252.0), 1e-6)
    dd_s = ((strat_eq / strat_eq.cummax()) - 1.0).min() * 100.0

    wins = [t for t in trades if t["return_pct"] > 0]
    losses = [t for t in trades if t["return_pct"] <= 0]
    win_rate = (len(wins) / len(trades) * 100.0) if trades else (100.0 if total_ret > 0 else 0.0)
    gross_win = sum(t["return_pct"] for t in wins)
    gross_loss = abs(sum(t["return_pct"] for t in losses))
    profit_factor = round(gross_win / max(gross_loss, 1e-4), 2) if gross_loss > 0 else (9.99 if gross_win > 0 else 0.0)

    metrics = {
        "total_return_pct": round(total_ret, 2),
        "buy_and_hold_return_pct": round(bh_ret, 2),
        "alpha_vs_buy_hold_pct": round(total_ret - bh_ret, 2),
        "cagr_pct": round(cagr, 2),
        "sharpe_ratio": round(sharpe, 3),
        "max_drawdown_pct": round(float(dd_s), 2),
        "trade_count": len(trades),
        "win_rate_pct": round(win_rate, 1),
        "profit_factor": profit_factor,
        "final_equity": round(float(strat_eq.iloc[-1]), 2),
    }

    run = BacktestRun(
        user_id=user.id,
        symbol=hist.symbol,
        exchange=hist.exchange.value,
        strategy_name=strat_u,
        params_json={
            "period": period,
            "initial_capital": initial_capital,
            "commission_bps": commission_bps,
            "fast_window": fast_window,
            "slow_window": slow_window,
        },
        metrics_json=metrics,
    )
    db.add(run)
    await db.commit()

    equity_curve = [
        {
            "date": datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d"),
            "strategy_equity": round(float(se), 2),
            "buy_hold_equity": round(float(bh), 2),
        }
        for t, se, bh in zip(times, strat_eq.tolist(), bh_eq.tolist())
    ]

    return {
        "run_id": run.id,
        "symbol": hist.symbol,
        "exchange": hist.exchange.value,
        "currency": hist.currency,
        "strategy": strat_u,
        "metrics": metrics,
        "equity_curve": equity_curve[-250:],
        "trades": trades[-50:],
    }


async def run_market_twin_simulation(
    db: AsyncSession,
    user: User,
    scenario: str = "MARKET_CRASH_15",
    portfolio_id: Optional[str] = None,
    holdings_input: Optional[List[dict]] = None,
    custom_market_shock_pct: float = -10.0,
    custom_usd_inr_shock_pct: float = 3.0,
    custom_rate_shock_bps: float = 50.0,
) -> Dict[str, Any]:
    """Stress-test portfolio against empirical beta + currency + rate shock factors."""
    weighted_assets, currency = await _resolve_portfolio_weights(
        db, user, holdings_input=holdings_input, portfolio_id=portfolio_id
    )
    presets = {
        "MARKET_CRASH_15": (-15.0, 4.0, 0.0, "Global equity risk-off selloff (-15% index, +4% USD flight to safety)"),
        "VOLATILITY_SPIKE": (-8.0, 2.5, 25.0, "Sudden implied volatility surge (-8% market, +25 bps spread widening)"),
        "RATE_HIKE_100BPS": (-6.0, 2.0, 100.0, "Central bank +100 bps tightening shock"),
        "INR_DEPRECIATION_5": (-2.5, 5.0, 25.0, "Rupee depreciation (+5% USD/INR benefiting USD/IT exporters)"),
        "TECH_PULLBACK_12": (-12.0, 1.0, 50.0, "Growth & Technology valuation compression"),
    }
    mkt_shock, fx_shock, rate_bps, desc_text = presets.get(
        scenario.upper(),
        (custom_market_shock_pct, custom_usd_inr_shock_pct, custom_rate_shock_bps, "Custom multi-factor macro stress scenario"),
    )

    asset_pairs = [(s, e) for s, e, _, _ in weighted_assets]
    ret_df = await _aligned_return_matrix(asset_pairs, period="1y")
    bench_hist = await market_data_provider.get_historical_candles(
        "SP500" if currency == "USD" else "NIFTY50", ExchangeCode.INDEX, interval="1d", period="1y", indicators=set()
    )
    b_series = pd.Series(
        [c.close for c in bench_hist.candles],
        index=[datetime.fromtimestamp(c.time, tz=timezone.utc).date() for c in bench_hist.candles],
        dtype=float,
    )
    b_series = b_series[~b_series.index.duplicated(keep="last")].pct_change().dropna()
    joined = ret_df.join(b_series.rename("__BENCH__"), how="inner").dropna()

    total_before = sum(v for _, _, _, v in weighted_assets)
    holding_impacts = []
    total_after = 0.0

    for s, e, w, val in weighted_assets:
        col = f"{s}:{e.value}"
        meta = lookup_instrument_meta(s, e)
        if "__BENCH__" in joined.columns and col in joined.columns and joined["__BENCH__"].var() > 1e-12:
            beta = float(joined[col].cov(joined["__BENCH__"]) / joined["__BENCH__"].var())
        else:
            beta = 1.0
        beta = float(np.clip(beta, -1.5, 2.5))

        sector = (meta.sector or "").lower()
        fx_sens = 0.45 if ("it" in sector or meta.currency == "USD") else (-0.15 if e == ExchangeCode.NSE else 0.0)
        if scenario.upper() == "TECH_PULLBACK_12" and ("tech" in sector or "it" in sector or "semi" in sector):
            beta *= 1.35
        rate_sens = -0.025 * (rate_bps / 25.0) if ("tech" in sector or "bank" in sector or "fin" in sector) else -0.01 * (rate_bps / 25.0)

        shock_pct = (beta * mkt_shock) + (fx_sens * fx_shock) + rate_sens
        shock_pct = float(np.clip(shock_pct, -65.0, 65.0))
        after_val = val * (1.0 + shock_pct / 100.0)
        total_after += after_val
        holding_impacts.append(
            {
                "symbol": s,
                "exchange": e.value,
                "sector": meta.sector or "General",
                "empirical_beta": round(beta, 2),
                "value_before": round(val, 2),
                "value_after": round(after_val, 2),
                "projected_impact_pct": round(shock_pct, 2),
                "projected_pnl": round(after_val - val, 2),
            }
        )

    total_pnl = total_after - total_before
    total_pct = (total_pnl / max(total_before, 1e-6)) * 100.0
    return {
        "scenario": scenario.upper(),
        "description": desc_text,
        "currency": currency,
        "parameters": {
            "market_shock_pct": mkt_shock,
            "usd_inr_shock_pct": fx_shock,
            "rate_shock_bps": rate_bps,
        },
        "total_value_before": round(total_before, 2),
        "total_value_after": round(total_after, 2),
        "projected_pnl": round(total_pnl, 2),
        "projected_impact_pct": round(total_pct, 2),
        "holdings": holding_impacts,
        "methodology": "Empirical 1Y OLS market beta combined with sector currency and interest-rate sensitivities.",
    }


async def get_market_replay_session(
    symbol: str, exchange: ExchangeCode, period: str = "6mo"
) -> Dict[str, Any]:
    """Return chronological historical bars with strictly causal rolling indicators for bar-by-bar replay."""
    clean = clean_canonical_symbol(symbol, exchange)
    try:
        hist = await market_data_provider.get_historical_candles(
            clean, exchange, interval="1d", period=period
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Indicators in compute_indicators (SMA, EMA, Wilder RSI, MACD, VWAP) are strictly causal up to bar i
    sma20_map = {p.time: p.value for p in hist.indicators.sma20}
    sma50_map = {p.time: p.value for p in hist.indicators.sma50}
    rsi_map = {p.time: p.value for p in hist.indicators.rsi14}

    bars = [
        {
            **c.model_dump(),
            "date": datetime.fromtimestamp(c.time, tz=timezone.utc).strftime("%Y-%m-%d"),
            "sma20": sma20_map.get(c.time),
            "sma50": sma50_map.get(c.time),
            "rsi14": rsi_map.get(c.time),
        }
        for c in hist.candles
    ]
    return {
        "symbol": hist.symbol,
        "exchange": hist.exchange.value,
        "currency": hist.currency,
        "total_bars": len(bars),
        "default_cursor": max(1, min(30, len(bars) // 3)),
        "bars": bars,
        "lookahead_guarantee": "Strictly causal indicators calculated per bar without future window leakage.",
    }


async def answer_research_query(
    db: AsyncSession,
    user: User,
    question: str,
    symbol: Optional[str] = None,
    exchange: Optional[ExchangeCode] = None,
) -> Dict[str, Any]:
    """Grounded AI Research Assistant citing verified platform quotes, DNA, forecasts, news, & portfolio."""
    q_upper = question.upper()
    resolved_sym = symbol
    resolved_ex = exchange

    if not resolved_sym:
        for item in CURATED_INSTRUMENTS:
            if re.search(rf"\b{re.escape(item['symbol'])}\b", q_upper):
                resolved_sym = item["symbol"]
                resolved_ex = item["exchange"]
                break

    citations: List[Dict[str, str]] = []
    sections: List[str] = []

    if resolved_sym and resolved_ex:
        clean = clean_canonical_symbol(resolved_sym, resolved_ex)
        try:
            quote = await market_data_provider.get_quote(clean, resolved_ex)
            citations.append(
                {
                    "type": "MARKET_QUOTE",
                    "label": f"{quote.symbol} ({quote.exchange.value})",
                    "detail": f"{quote.currency} {quote.last_price:,.2f} ({quote.change_percent:+.2f}%) as of {quote.as_of_utc.strftime('%Y-%m-%d %H:%M UTC')}",
                }
            )
            sections.append(
                f"**{quote.name} ({quote.symbol}:{quote.exchange.value})** last traded at **{quote.currency} {quote.last_price:,.2f}** "
                f"({quote.change:+.2f} / {quote.change_percent:+.2f}%), session status **{quote.market_status}** ({quote.feed_type})."
            )
        except Exception as exc:
            sections.append(f"Live quote unavailable for {clean}: {exc}")

        try:
            dna = await build_stock_dna_and_xai(clean, resolved_ex)
            sc = dna["dna_scores"]
            beh = dna["historical_behavior"]
            sections.append(
                f"**Quantitative Stock DNA**: Momentum Score **{sc['momentum_score']}/100**, Volatility Risk **{sc['volatility_risk_score']}/100** "
                f"(Risk Class: **{sc['risk_classification']}**), 1M Return **{beh['return_1m_pct']:+.2f}%**, 3M Return **{beh['return_3m_pct']:+.2f}%**, "
                f"Annualized Volatility **{beh['annualized_volatility_pct']:.2f}%**, 1Y Max Drawdown **{beh['max_drawdown_1y_pct']:.2f}%**."
            )
            citations.append({"type": "STOCK_DNA", "label": "Stock DNA", "detail": f"Risk {sc['risk_classification']}, Vol {beh['annualized_volatility_pct']}%"})
        except Exception:
            pass

        fc_res = await db.execute(
            select(ForecastRun)
            .where(ForecastRun.symbol == clean, ForecastRun.exchange == resolved_ex)
            .order_by(desc(ForecastRun.created_at))
            .limit(4)
        )
        fcs = list(fc_res.scalars().all())
        if fcs:
            fc_lines = [
                f"{r.model_type.value} ({r.horizon_days}d): {r.predictions_json.get('signal_bias')} -> {r.predictions_json.get('projected_end_price')} (Dir Acc: {r.metrics_json.get('directional_accuracy')}%)"
                for r in fcs
            ]
            sections.append("**Stored AI Forecasts**: " + " | ".join(fc_lines))
            citations.append({"type": "FORECAST", "label": "Stored ML Runs", "detail": f"{len(fcs)} latest forecast runs"})

        try:
            news = await fetch_market_news_sentiment(db, symbol=clean, exchange=resolved_ex, limit=5)
            sections.append(
                f"**News Sentiment ({news.overall_sentiment.value})**: Avg VADER score `{news.average_score:+.3f}` across {news.article_count} verified articles."
            )
            citations.append({"type": "NEWS", "label": "RSS + VADER News", "detail": f"{news.article_count} headlines ({news.overall_sentiment.value})"})
        except Exception:
            pass

    if any(k in q_upper for k in ("PORTFOLIO", "RISK", "ACCOUNT", "POSITION", "HOLDING", "MY ")):
        if user.active_account_id:
            acc = (
                await db.execute(
                    select(TradingAccount).where(TradingAccount.id == user.active_account_id)
                )
            ).scalar_one_or_none()
            if acc:
                pos = list(
                    (
                        await db.execute(
                            select(Position).where(Position.account_id == acc.id, Position.quantity > 0)
                        )
                    )
                    .scalars()
                    .all()
                )
                sections.append(
                    f"**Active Account ({acc.account_type.value} - {acc.label})**: Available Cash **{acc.currency} {float(acc.cash_balance):,.2f}**, Open Positions: **{len(pos)}**."
                )
                citations.append({"type": "ACCOUNT", "label": acc.label, "detail": f"{len(pos)} active positions"})

    if not sections:
        sections.append(
            "Ask about any tracked NSE, BSE, NASDAQ, NYSE, Index, Crypto, or Forex instrument (for example `RELIANCE`, `TCS`, `AAPL`, `NVDA`, `NIFTY50`, `USDINR`, `BTCUSD`), "
            "or include `my portfolio` to inspect your account holdings, Stock DNA, latest AI forecasts, and verified news sentiment."
        )

    sections.append(
        "_Note: All metrics above come strictly from verified platform quotes, historical OHLCV, persisted AI runs, and account records — for analytical support only, not financial advice._"
    )

    return {
        "question": question,
        "resolved_symbol": resolved_sym,
        "resolved_exchange": resolved_ex.value if resolved_ex else None,
        "answered_at_utc": datetime.now(timezone.utc).isoformat(),
        "answer_markdown": "\n\n".join(sections),
        "citations": citations,
    }
