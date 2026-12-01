"""Feature engineering pipeline on verified historical OHLCV data."""

from typing import List, Tuple

import numpy as np
import pandas as pd

FEATURE_COLUMNS: List[str] = [
    "ret_1",
    "ret_5",
    "ret_10",
    "vol_10",
    "vol_20",
    "sma_10_ratio",
    "sma_20_ratio",
    "sma_50_ratio",
    "rsi_14",
    "macd_diff",
    "bb_pct",
    "atr_pct",
    "vol_z",
    "lag_1",
    "lag_2",
    "lag_3",
]


def compute_feature_frame(
    df: pd.DataFrame, include_target: bool = True
) -> Tuple[pd.DataFrame, List[str]]:
    """Transform OHLCV DataFrame into leak-free technical + lag features.

    Expects columns: ['time', 'Open', 'High', 'Low', 'Close', 'Volume'].
    """
    work = df.copy().reset_index(drop=True)
    close = work["Close"].astype(float)
    high = work["High"].astype(float)
    low = work["Low"].astype(float)
    volume = work["Volume"].astype(float).replace(0, np.nan).ffill().fillna(1.0)

    log_ret = np.log(close / close.shift(1))
    work["ret_1"] = log_ret
    work["ret_5"] = np.log(close / close.shift(5))
    work["ret_10"] = np.log(close / close.shift(10))

    work["vol_10"] = log_ret.rolling(10).std()
    work["vol_20"] = log_ret.rolling(20).std()

    sma10 = close.rolling(10).mean()
    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    work["sma_10_ratio"] = (close / sma10) - 1.0
    work["sma_20_ratio"] = (close / sma20) - 1.0
    work["sma_50_ratio"] = (close / sma50) - 1.0

    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    work["rsi_14"] = rsi.where(avg_loss != 0, 100.0) / 100.0

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    work["macd_diff"] = (macd - signal) / close

    bb_std = close.rolling(20).std(ddof=0).replace(0, np.nan)
    work["bb_pct"] = (close - sma20) / (2.0 * bb_std)

    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    work["atr_pct"] = tr.rolling(14).mean() / close

    vol_mean = volume.rolling(20).mean()
    vol_std = volume.rolling(20).std().replace(0, np.nan)
    work["vol_z"] = ((volume - vol_mean) / vol_std).fillna(0.0).clip(-4.0, 4.0)

    work["lag_1"] = log_ret.shift(1)
    work["lag_2"] = log_ret.shift(2)
    work["lag_3"] = log_ret.shift(3)

    if include_target:
        work["target_ret"] = np.log(close.shift(-1) / close)
        required = FEATURE_COLUMNS + ["target_ret"]
    else:
        required = FEATURE_COLUMNS

    work = work.replace([np.inf, -np.inf], np.nan).dropna(subset=required).reset_index(
        drop=True
    )
    return work, FEATURE_COLUMNS
