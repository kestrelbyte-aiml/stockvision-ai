"""Explainable AI feature attribution and Stock DNA quantitative profiling."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.db.models import ExchangeCode
from app.services.market_data.catalog import lookup_instrument_meta
from app.services.market_data.indicators import compute_indicators
from app.services.market_data.provider import market_data_provider


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(float(max(low, min(high, value))), 1)


async def build_stock_dna_and_xai(
    symbol: str,
    exchange: ExchangeCode,
    news_items: Optional[List[dict]] = None,
) -> Dict[str, Any]:
    """Compute transparent Stock DNA scores and XAI factor drivers from verified market & fundamental data."""
    meta = lookup_instrument_meta(symbol, exchange)
    history = await market_data_provider.get_historical_candles(
        symbol=meta.symbol,
        exchange=exchange,
        interval="1d",
        period="1y",
    )
    fundamentals, _, _ = await market_data_provider.get_fundamentals_and_financials(
        symbol=meta.symbol, exchange=exchange
    )

    df = pd.DataFrame([c.model_dump() for c in history.candles])
    closes = df["close"].astype(float)
    volumes = df["volume"].astype(float)
    returns = closes.pct_change().dropna()

    # 1. Benchmark correlation (NIFTY50 for India, SP500 for International/Crypto, USDINR fallback for Forex)
    bench_sym = "NIFTY50" if exchange in (ExchangeCode.NSE, ExchangeCode.BSE) else "SP500"
    corr_value: Optional[float] = None
    beta_calc: Optional[float] = None
    try:
        bench_hist = await market_data_provider.get_historical_candles(
            symbol=bench_sym, exchange=ExchangeCode.INDEX, interval="1d", period="1y"
        )
        b_df = pd.DataFrame([c.model_dump() for c in bench_hist.candles])
        merged = pd.merge(
            df[["time", "close"]].rename(columns={"close": "asset"}),
            b_df[["time", "close"]].rename(columns={"close": "bench"}),
            on="time",
            how="inner",
        )
        if len(merged) > 30:
            a_ret = merged["asset"].pct_change().dropna()
            b_ret = merged["bench"].pct_change().dropna()
            corr_raw = float(a_ret.corr(b_ret))
            b_var = float(b_ret.var())
            if not np.isnan(corr_raw):
                corr_value = round(corr_raw, 3)
            if b_var > 1e-12:
                cov = float(a_ret.cov(b_ret))
                if not np.isnan(cov):
                    beta_calc = round(cov / b_var, 3)
    except Exception:
        pass

    # 2. Technical factors from verified OHLCV
    ind_df = df.rename(
        columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"}
    )
    bundle = compute_indicators(ind_df)
    last_close = float(closes.iloc[-1])
    rsi_val = next((p.value for p in reversed(bundle.rsi14) if p.value is not None), None)
    sma20_val = next((p.value for p in reversed(bundle.sma20) if p.value is not None), None)
    sma50_val = next((p.value for p in reversed(bundle.sma50) if p.value is not None), None)
    ema12_val = next((p.value for p in reversed(bundle.ema12) if p.value is not None), None)
    ema26_val = next((p.value for p in reversed(bundle.ema26) if p.value is not None), None)
    macd_pt = next((p for p in reversed(bundle.macd) if p.histogram is not None), None)
    atr_val = next((p.value for p in reversed(bundle.atr14) if p.value is not None), None)

    ret_1m = float((closes.iloc[-1] / closes.iloc[max(0, len(closes) - 22)] - 1.0) * 100.0) if len(closes) > 2 else 0.0
    ret_3m = float((closes.iloc[-1] / closes.iloc[max(0, len(closes) - 64)] - 1.0) * 100.0) if len(closes) > 10 else 0.0
    ann_vol = float(returns.std() * np.sqrt(252) * 100.0) if len(returns) > 5 else 0.0

    avg_vol_20 = float(volumes.tail(20).mean()) if len(volumes) >= 5 else 0.0
    vol_ratio = float(volumes.iloc[-1] / avg_vol_20) if avg_vol_20 > 0 else 1.0

    # Rolling drawdown
    cum_max = closes.cummax()
    drawdowns = (closes / cum_max) - 1.0
    max_drawdown_pct = round(float(drawdowns.min() * 100.0), 2)

    # 3. Transparent DNA Pillar Scores (0-100)
    # Momentum Score: 40% trend vs SMA20/SMA50, 35% 1M/3M return percentile, 25% RSI balance
    trend_pts = 50.0
    if sma20_val and sma50_val:
        if last_close > sma20_val > sma50_val:
            trend_pts = 85.0
        elif last_close > sma50_val:
            trend_pts = 68.0
        elif last_close < sma20_val < sma50_val:
            trend_pts = 20.0
        else:
            trend_pts = 40.0
    ret_pts = _clamp(50.0 + ret_1m * 1.6 + ret_3m * 0.7)
    rsi_pts = _clamp(rsi_val if rsi_val is not None else 50.0)
    momentum_score = _clamp(0.40 * trend_pts + 0.35 * ret_pts + 0.25 * rsi_pts)

    # Volatility Risk Score (higher = higher volatility / risk)
    volatility_score = _clamp((ann_vol / 60.0) * 100.0)
    if ann_vol < 18.0:
        risk_class = "LOW"
    elif ann_vol < 35.0:
        risk_class = "MODERATE"
    elif ann_vol < 55.0:
        risk_class = "HIGH"
    else:
        risk_class = "EXTREME"

    # Growth Score & Financial Health Score (only when real fundamental fields exist; never invented)
    growth_score: Optional[float] = None
    health_score: Optional[float] = None
    if fundamentals.available:
        growth_signals: List[float] = []
        if fundamentals.revenue_growth is not None:
            growth_signals.append(_clamp(50.0 + fundamentals.revenue_growth * 150.0))
        if fundamentals.earnings_growth is not None:
            growth_signals.append(_clamp(50.0 + fundamentals.earnings_growth * 100.0))
        if growth_signals:
            growth_score = round(sum(growth_signals) / len(growth_signals), 1)

        health_signals: List[float] = []
        if fundamentals.roe is not None:
            health_signals.append(_clamp(35.0 + fundamentals.roe * 180.0))
        if fundamentals.profit_margin is not None:
            health_signals.append(_clamp(35.0 + fundamentals.profit_margin * 200.0))
        if fundamentals.current_ratio is not None:
            health_signals.append(_clamp(fundamentals.current_ratio * 35.0))
        if fundamentals.debt_to_equity is not None:
            health_signals.append(_clamp(95.0 - fundamentals.debt_to_equity * 0.4))
        if health_signals:
            health_score = round(sum(health_signals) / len(health_signals), 1)

    # 4. Explainable AI Attribution Factors
    avg_news_score: Optional[float] = None
    if news_items:
        scores = [float(item.get("sentiment_score", 0.0)) for item in news_items]
        if scores:
            avg_news_score = round(sum(scores) / len(scores), 4)

    factor_attributions = [
        {
            "factor": "RSI (14-Day Momentum Oscillator)",
            "raw_value": f"{rsi_val:.2f}" if rsi_val is not None else "N/A",
            "impact": "BULLISH" if (rsi_val or 50) > 55 else ("BEARISH" if (rsi_val or 50) < 42 else "NEUTRAL"),
            "contribution_score": round(((rsi_val or 50.0) - 50.0) * 1.4, 2),
            "explanation": (
                "RSI > 70 flags overbought territory; 55-70 shows positive momentum; < 40 reflects selling pressure."
            ),
        },
        {
            "factor": "Moving Average Regime (Price / SMA20 / SMA50)",
            "raw_value": f"Close {last_close:.2f} vs SMA20 {sma20_val or 0:.2f} / SMA50 {sma50_val or 0:.2f}",
            "impact": "BULLISH" if trend_pts >= 65 else ("BEARISH" if trend_pts <= 35 else "NEUTRAL"),
            "contribution_score": round((trend_pts - 50.0) * 0.9, 2),
            "explanation": "Evaluates medium-term trend alignment across 20-day and 50-day simple moving averages.",
        },
        {
            "factor": "MACD Histogram & EMA (12/26) Spread",
            "raw_value": f"{macd_pt.histogram:.4f}" if macd_pt and macd_pt.histogram is not None else "N/A",
            "impact": (
                "BULLISH"
                if (macd_pt and macd_pt.histogram is not None and macd_pt.histogram > 0 and (ema12_val or 0) >= (ema26_val or 0))
                else ("BEARISH" if (macd_pt and macd_pt.histogram is not None and macd_pt.histogram < 0) else "NEUTRAL")
            ),
            "contribution_score": round(
                float(np.clip(((macd_pt.histogram if macd_pt and macd_pt.histogram else 0.0) / max(last_close * 0.01, 1e-6)) * 25.0, -40.0, 40.0)),
                2,
            ),
            "explanation": "Positive MACD histogram & EMA12 > EMA26 indicates accelerating upward trend velocity.",
        },
        {
            "factor": "Volume Confirmation vs 20D Average",
            "raw_value": f"{vol_ratio:.2f}x baseline",
            "impact": "BULLISH" if (vol_ratio > 1.25 and ret_1m >= 0) else ("BEARISH" if (vol_ratio > 1.25 and ret_1m < 0) else "NEUTRAL"),
            "contribution_score": round(float(np.clip((vol_ratio - 1.0) * (20.0 if ret_1m >= 0 else -20.0), -30.0, 30.0)), 2),
            "explanation": "Measures institutional participation relative to trailing 20-session average share volume.",
        },
        {
            "factor": "Realized Annualized Volatility & ATR",
            "raw_value": f"{ann_vol:.2f}% vol | ATR {atr_val or 0:.2f}",
            "impact": "BEARISH" if ann_vol > 40 else "NEUTRAL",
            "contribution_score": round(-float(np.clip((ann_vol - 25.0) * 0.6, -15.0, 25.0)), 2),
            "explanation": "Higher realized volatility widens prediction confidence intervals and reduces short-term signal precision.",
        },
        {
            "factor": "Recent News VADER Sentiment",
            "raw_value": f"{avg_news_score:+.3f}" if avg_news_score is not None else "No verified articles cached",
            "impact": (
                "BULLISH"
                if (avg_news_score is not None and avg_news_score >= 0.08)
                else ("BEARISH" if (avg_news_score is not None and avg_news_score <= -0.08) else "NEUTRAL")
            ),
            "contribution_score": round((avg_news_score or 0.0) * 35.0, 2),
            "explanation": "Aggregated financial-lexicon VADER compound score across recent verified news headlines.",
        },
        {
            "factor": "Fundamental Quality & Valuation",
            "raw_value": (
                f"PE {fundamentals.trailing_pe:.1f} | ROE {((fundamentals.roe or 0) * 100):.1f}%"
                if fundamentals.available and (fundamentals.trailing_pe is not None or fundamentals.roe is not None)
                else "Unavailable from upstream"
            ),
            "impact": (
                "BULLISH"
                if (health_score is not None and health_score >= 60)
                else ("BEARISH" if (health_score is not None and health_score < 40) else "NEUTRAL")
            ),
            "contribution_score": round(((health_score or 50.0) - 50.0) * 0.6, 2) if health_score is not None else 0.0,
            "explanation": "Derived strictly from reported upstream valuation, ROE, margins, and leverage ratios when available.",
        },
    ]

    return {
        "symbol": meta.symbol,
        "exchange": meta.exchange.value,
        "as_of_utc": datetime.now(timezone.utc).isoformat(),
        "dna_scores": {
            "momentum_score": momentum_score,
            "volatility_risk_score": volatility_score,
            "growth_score": growth_score,
            "financial_health_score": health_score,
            "risk_classification": risk_class,
        },
        "historical_behavior": {
            "return_1m_pct": round(ret_1m, 2),
            "return_3m_pct": round(ret_3m, 2),
            "annualized_volatility_pct": round(ann_vol, 2),
            "max_drawdown_1y_pct": max_drawdown_pct,
            "benchmark_symbol": bench_sym,
            "benchmark_correlation": corr_value,
            "estimated_beta": fundamentals.beta if fundamentals.beta is not None else beta_calc,
        },
        "methodology": {
            "momentum_formula": "40% Price/SMA20/SMA50 trend regime + 35% 1M/3M return score + 25% RSI-14 regime.",
            "volatility_formula": "Annualized 252-day standard deviation of daily returns scaled against 60% high-risk ceiling.",
            "growth_formula": "Equal-weighted revenue growth and earnings growth reported by upstream fundamentals (null if unavailable).",
            "health_formula": "Equal-weighted ROE, profit margin, current ratio, and inverse debt-to-equity (null if unavailable).",
        },
        "xai_drivers": factor_attributions,
        "fundamentals_available": fundamentals.available,
    }
