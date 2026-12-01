"""Random Forest, XGBoost, and LSTM forecasting engines with chronological evaluation."""

import os
import uuid
from datetime import datetime, timezone
from typing import Callable, List, Tuple

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import MinMaxScaler, StandardScaler
from xgboost import XGBRegressor

from app.db.models import ForecastModelType
from app.schemas.forecasting import (
    BacktestPoint,
    FeatureImportanceItem,
    ForecastMetrics,
    ForecastPoint,
    ModelForecastResult,
)
from app.services.forecasting.features import FEATURE_COLUMNS, compute_feature_frame


def _future_weekday_timestamps(last_ts: int, horizon_days: int) -> List[int]:
    """Generate next N weekday UNIX timestamps after last_ts."""
    dt = datetime.fromtimestamp(last_ts, tz=timezone.utc)
    result: List[int] = []
    cur = dt
    while len(result) < horizon_days:
        cur = pd.Timestamp(cur) + pd.Timedelta(days=1)
        if cur.weekday() < 5:
            result.append(int(cur.timestamp()))
    return result


def _compute_metrics(
    prev_closes: np.ndarray,
    actual_next_closes: np.ndarray,
    pred_rets: np.ndarray,
    actual_rets: np.ndarray,
    times: np.ndarray,
    train_samples: int,
) -> Tuple[ForecastMetrics, List[BacktestPoint], float]:
    clipped_rets = np.clip(pred_rets, -0.15, 0.15)
    pred_prices = prev_closes * np.exp(clipped_rets)

    errors = actual_next_closes - pred_prices
    rmse = float(np.sqrt(np.mean(errors**2)))
    mae = float(np.mean(np.abs(errors)))
    mape = float(
        np.mean(np.abs(errors) / np.maximum(actual_next_closes, 1e-6)) * 100.0
    )

    actual_dir = np.sign(actual_rets)
    pred_dir = np.sign(clipped_rets)
    dir_acc = float(np.mean(actual_dir == pred_dir) * 100.0)

    residual_std = float(np.std(actual_rets - clipped_rets))
    residual_std = max(residual_std, 0.005)

    backtest = [
        BacktestPoint(
            time=int(t),
            actual_price=round(float(a), 4),
            predicted_price=round(float(p), 4),
        )
        for t, a, p in zip(times[-60:], actual_next_closes[-60:], pred_prices[-60:])
    ]

    metrics = ForecastMetrics(
        rmse=round(rmse, 4),
        mae=round(mae, 4),
        mape=round(mape, 2),
        directional_accuracy=round(dir_acc, 2),
        train_samples=train_samples,
        test_samples=len(actual_next_closes),
    )
    return metrics, backtest, residual_std


def _recursive_tabular_forecast(
    raw_df: pd.DataFrame,
    horizon_days: int,
    predict_next_ret: Callable[[np.ndarray], float],
    residual_std: float,
) -> List[ForecastPoint]:
    """Generate multi-step forecasts by rolling predicted closes forward."""
    working = raw_df.tail(90).copy().reset_index(drop=True)
    last_ts = int(working["time"].iloc[-1])
    future_ts = _future_weekday_timestamps(last_ts, horizon_days)
    avg_vol = float(working["Volume"].tail(20).mean() or 1.0)

    points: List[ForecastPoint] = []
    cur_price = float(working["Close"].iloc[-1])

    for step_idx, ts in enumerate(future_ts, start=1):
        feat_df, cols = compute_feature_frame(working, include_target=False)
        x_latest = feat_df[cols].iloc[-1:].to_numpy(dtype=float)
        pred_ret = float(np.clip(predict_next_ret(x_latest), -0.08, 0.08))
        next_price = cur_price * float(np.exp(pred_ret))

        band_mult = 1.96 * residual_std * np.sqrt(step_idx)
        lower = next_price * float(np.exp(-band_mult))
        upper = next_price * float(np.exp(band_mult))

        points.append(
            ForecastPoint(
                step=step_idx,
                time=ts,
                date_str=datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"),
                predicted_price=round(next_price, 4),
                lower_bound=round(lower, 4),
                upper_bound=round(upper, 4),
            )
        )

        new_row = pd.DataFrame(
            [
                {
                    "time": ts,
                    "Open": cur_price,
                    "High": max(cur_price, next_price),
                    "Low": min(cur_price, next_price),
                    "Close": next_price,
                    "Volume": avg_vol,
                }
            ]
        )
        working = pd.concat([working, new_row], ignore_index=True)
        cur_price = next_price

    return points


def _build_model_result(
    model_type: ForecastModelType,
    metrics: ForecastMetrics,
    predictions: List[ForecastPoint],
    backtest: List[BacktestPoint],
    importances: List[FeatureImportanceItem],
    last_close: float,
) -> ModelForecastResult:
    end_price = predictions[-1].predicted_price if predictions else last_close
    pct = round(((end_price - last_close) / last_close) * 100.0, 2) if last_close else 0.0
    if pct >= 1.0:
        bias = "BULLISH"
    elif pct <= -1.0:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    return ModelForecastResult(
        run_id=str(uuid.uuid4()),
        model_type=model_type,
        metrics=metrics,
        predictions=predictions,
        backtest_series=backtest,
        feature_importances=importances,
        projected_end_price=round(end_price, 4),
        projected_change_pct=pct,
        signal_bias=bias,
    )


def _extract_importances(
    raw_importances: np.ndarray, cols: List[str]
) -> List[FeatureImportanceItem]:
    pairs = sorted(
        zip(cols, raw_importances.tolist()), key=lambda x: x[1], reverse=True
    )[:8]
    return [
        FeatureImportanceItem(feature=name, importance=round(float(val), 4))
        for name, val in pairs
    ]


def train_and_forecast_random_forest(
    raw_df: pd.DataFrame, horizon_days: int
) -> ModelForecastResult:
    """Train RandomForestRegressor on chronological split and forecast H days."""
    feat_df, cols = compute_feature_frame(raw_df, include_target=True)
    split_idx = int(len(feat_df) * 0.8)

    X = feat_df[cols].to_numpy(dtype=float)
    y = feat_df["target_ret"].to_numpy(dtype=float)
    closes = feat_df["Close"].to_numpy(dtype=float)
    times = feat_df["time"].to_numpy(dtype=int)

    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]
    closes_test = closes[split_idx:]
    times_test = times[split_idx:]

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    model = RandomForestRegressor(
        n_estimators=160,
        max_depth=8,
        min_samples_leaf=4,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train_s, y_train)
    pred_test_ret = model.predict(X_test_s)
    actual_next_closes = closes_test * np.exp(y_test)

    metrics, backtest, res_std = _compute_metrics(
        closes_test,
        actual_next_closes,
        pred_test_ret,
        y_test,
        times_test,
        train_samples=len(X_train),
    )

    predictions = _recursive_tabular_forecast(
        raw_df=raw_df,
        horizon_days=horizon_days,
        predict_next_ret=lambda row: float(model.predict(scaler.transform(row))[0]),
        residual_std=res_std,
    )
    importances = _extract_importances(model.feature_importances_, cols)
    last_close = float(raw_df["Close"].iloc[-1])

    return _build_model_result(
        ForecastModelType.RANDOM_FOREST,
        metrics,
        predictions,
        backtest,
        importances,
        last_close,
    )


def train_and_forecast_xgboost(
    raw_df: pd.DataFrame, horizon_days: int
) -> ModelForecastResult:
    """Train regularized XGBRegressor on chronological split and forecast H days."""
    feat_df, cols = compute_feature_frame(raw_df, include_target=True)
    split_idx = int(len(feat_df) * 0.8)

    X = feat_df[cols].to_numpy(dtype=float)
    y = feat_df["target_ret"].to_numpy(dtype=float)
    closes = feat_df["Close"].to_numpy(dtype=float)
    times = feat_df["time"].to_numpy(dtype=int)

    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]
    closes_test = closes[split_idx:]
    times_test = times[split_idx:]

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    model = XGBRegressor(
        n_estimators=160,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_alpha=0.1,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=2,
        verbosity=0,
    )
    model.fit(X_train_s, y_train)
    pred_test_ret = model.predict(X_test_s)
    actual_next_closes = closes_test * np.exp(y_test)

    metrics, backtest, res_std = _compute_metrics(
        closes_test,
        actual_next_closes,
        pred_test_ret,
        y_test,
        times_test,
        train_samples=len(X_train),
    )

    predictions = _recursive_tabular_forecast(
        raw_df=raw_df,
        horizon_days=horizon_days,
        predict_next_ret=lambda row: float(model.predict(scaler.transform(row))[0]),
        residual_std=res_std,
    )
    importances = _extract_importances(model.feature_importances_, cols)
    last_close = float(raw_df["Close"].iloc[-1])

    return _build_model_result(
        ForecastModelType.XGBOOST,
        metrics,
        predictions,
        backtest,
        importances,
        last_close,
    )


def train_and_forecast_lstm(
    raw_df: pd.DataFrame, horizon_days: int, seq_len: int = 20
) -> ModelForecastResult:
    """Train Keras LSTM sequence model on leak-free chronological windows."""
    import tensorflow as tf

    tf.keras.utils.set_random_seed(42)

    feat_df, cols = compute_feature_frame(raw_df, include_target=True)
    X_raw = feat_df[cols].to_numpy(dtype=float)
    y_raw = feat_df["target_ret"].to_numpy(dtype=float)
    closes_raw = feat_df["Close"].to_numpy(dtype=float)
    times_raw = feat_df["time"].to_numpy(dtype=int)

    split_row = int(len(feat_df) * 0.8)
    scaler = MinMaxScaler(feature_range=(-1.0, 1.0))
    scaler.fit(X_raw[:split_row])
    X_scaled = scaler.transform(X_raw)

    sequences: List[np.ndarray] = []
    targets: List[float] = []
    closes_seq: List[float] = []
    times_seq: List[int] = []
    is_train_seq: List[bool] = []

    for i in range(seq_len, len(X_scaled)):
        sequences.append(X_scaled[i - seq_len : i])
        targets.append(float(y_raw[i]))
        closes_seq.append(float(closes_raw[i]))
        times_seq.append(int(times_raw[i]))
        is_train_seq.append(i < split_row)

    X_seq = np.array(sequences, dtype=np.float32)
    y_seq = np.array(targets, dtype=np.float32)
    mask_train = np.array(is_train_seq, dtype=bool)

    X_train, y_train = X_seq[mask_train], y_seq[mask_train]
    X_test, y_test = X_seq[~mask_train], y_seq[~mask_train]
    closes_test = np.array(closes_seq)[~mask_train]
    times_test = np.array(times_seq)[~mask_train]

    model = tf.keras.Sequential(
        [
            tf.keras.layers.Input(shape=(seq_len, len(cols))),
            tf.keras.layers.LSTM(32, return_sequences=False),
            tf.keras.layers.Dropout(0.2),
            tf.keras.layers.Dense(16, activation="relu"),
            tf.keras.layers.Dense(1),
        ]
    )
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=0.002),
        loss="mse",
    )

    early_stop = tf.keras.callbacks.EarlyStopping(
        monitor="val_loss", patience=3, restore_best_weights=True
    )
    model.fit(
        X_train,
        y_train,
        validation_split=0.15,
        epochs=16,
        batch_size=16,
        callbacks=[early_stop],
        verbose=0,
    )

    pred_test_ret = model.predict(X_test, verbose=0).reshape(-1)
    actual_next_closes = closes_test * np.exp(y_test)

    metrics, backtest, res_std = _compute_metrics(
        closes_test,
        actual_next_closes,
        pred_test_ret,
        y_test,
        times_test,
        train_samples=len(X_train),
    )

    # Recursive multi-step forecast using sliding feature window
    working = raw_df.tail(110).copy().reset_index(drop=True)
    last_ts = int(working["time"].iloc[-1])
    future_ts = _future_weekday_timestamps(last_ts, horizon_days)
    avg_vol = float(working["Volume"].tail(20).mean() or 1.0)

    points: List[ForecastPoint] = []
    cur_price = float(working["Close"].iloc[-1])

    for step_idx, ts in enumerate(future_ts, start=1):
        w_feat, _ = compute_feature_frame(working, include_target=False)
        window_scaled = scaler.transform(w_feat[cols].tail(seq_len).to_numpy(dtype=float))
        x_seq_in = window_scaled.reshape(1, seq_len, len(cols)).astype(np.float32)
        pred_ret = float(np.clip(model.predict(x_seq_in, verbose=0)[0][0], -0.08, 0.08))
        next_price = cur_price * float(np.exp(pred_ret))

        band_mult = 1.96 * res_std * np.sqrt(step_idx)
        lower = next_price * float(np.exp(-band_mult))
        upper = next_price * float(np.exp(band_mult))

        points.append(
            ForecastPoint(
                step=step_idx,
                time=ts,
                date_str=datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"),
                predicted_price=round(next_price, 4),
                lower_bound=round(lower, 4),
                upper_bound=round(upper, 4),
            )
        )

        new_row = pd.DataFrame(
            [
                {
                    "time": ts,
                    "Open": cur_price,
                    "High": max(cur_price, next_price),
                    "Low": min(cur_price, next_price),
                    "Close": next_price,
                    "Volume": avg_vol,
                }
            ]
        )
        working = pd.concat([working, new_row], ignore_index=True)
        cur_price = next_price

    last_close = float(raw_df["Close"].iloc[-1])
    return _build_model_result(
        ForecastModelType.LSTM,
        metrics,
        points,
        backtest,
        [],
        last_close,
    )
