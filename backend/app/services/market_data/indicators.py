"""Deterministic technical indicators computed from verified OHLCV data."""

from typing import List, Optional, Set

import numpy as np
import pandas as pd

from app.schemas.markets import (
    BollingerPoint,
    IndicatorBundle,
    IndicatorPoint,
    MacdPoint,
)


def _to_optional_float(value: float) -> Optional[float]:
    if value is None or np.isnan(value) or np.isinf(value):
        return None
    return round(float(value), 4)


def _series_to_points(times: List[int], series: pd.Series) -> List[IndicatorPoint]:
    return [
        IndicatorPoint(time=t, value=_to_optional_float(val))
        for t, val in zip(times, series.tolist())
    ]


def compute_indicators(
    df: pd.DataFrame, requested: Optional[Set[str]] = None
) -> IndicatorBundle:
    """Compute requested technical indicators on an OHLCV DataFrame.

    Expected columns: ['time', 'Open', 'High', 'Low', 'Close', 'Volume'].
    """
    if df.empty:
        return IndicatorBundle()

    active = {item.strip().lower() for item in requested} if requested else {
        "sma20",
        "sma50",
        "ema12",
        "ema26",
        "vwap",
        "rsi14",
        "atr14",
        "macd",
        "bollinger",
    }

    times = [int(t) for t in df["time"].tolist()]
    close = df["Close"].astype(float)
    high = df["High"].astype(float)
    low = df["Low"].astype(float)
    volume = df["Volume"].astype(float)

    bundle = IndicatorBundle()

    if "sma20" in active:
        bundle.sma20 = _series_to_points(times, close.rolling(window=20).mean())

    if "sma50" in active:
        bundle.sma50 = _series_to_points(times, close.rolling(window=50).mean())

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()

    if "ema12" in active:
        bundle.ema12 = _series_to_points(times, ema12)

    if "ema26" in active:
        bundle.ema26 = _series_to_points(times, ema26)

    if "vwap" in active:
        typical_price = (high + low + close) / 3.0
        cum_vol = volume.cumsum().replace(0, np.nan)
        vwap = (typical_price * volume).cumsum() / cum_vol
        bundle.vwap = _series_to_points(times, vwap)

    if "rsi14" in active:
        delta = close.diff()
        gain = delta.clip(lower=0.0)
        loss = -delta.clip(upper=0.0)
        avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        # Handle zero-loss uptrends cleanly (RSI = 100)
        rsi = rsi.where(avg_loss != 0, 100.0)
        rsi.iloc[:13] = np.nan
        bundle.rsi14 = _series_to_points(times, rsi)

    if "atr14" in active:
        prev_close = close.shift(1)
        tr = pd.concat(
            [
                high - low,
                (high - prev_close).abs(),
                (low - prev_close).abs(),
            ],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(window=14).mean()
        bundle.atr14 = _series_to_points(times, atr)

    if "macd" in active:
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        histogram = macd_line - signal_line
        bundle.macd = [
            MacdPoint(
                time=t,
                macd=_to_optional_float(m),
                signal=_to_optional_float(s),
                histogram=_to_optional_float(h),
            )
            for t, m, s, h in zip(
                times,
                macd_line.tolist(),
                signal_line.tolist(),
                histogram.tolist(),
            )
        ]

    if "bollinger" in active or "bb" in active:
        middle = close.rolling(window=20).mean()
        std = close.rolling(window=20).std(ddof=0)
        upper = middle + (2.0 * std)
        lower = middle - (2.0 * std)
        bundle.bollinger = [
            BollingerPoint(
                time=t,
                upper=_to_optional_float(u),
                middle=_to_optional_float(m),
                lower=_to_optional_float(l),
            )
            for t, u, m, l in zip(
                times, upper.tolist(), middle.tolist(), lower.tolist()
            )
        ]

    return bundle
