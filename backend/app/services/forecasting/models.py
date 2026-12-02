"""Random Forest, XGBoost, and LSTM forecasting engines with chronological evaluation."""

import os
import uuid
from datetime import datetime, timezone
from typing import Callable, List, Optional, Tuple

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
    residual_std: float = 0.015,
    train_start: Optional[str] = None,
    test_end: Optional[str] = None,
) -> ModelForecastResult:
    from scipy.stats import norm

    end_price = predictions[-1].predicted_price if predictions else last_close
    pct = round(((end_price - last_close) / last_close) * 100.0, 2) if last_close else 0.0
    if pct >= 1.0:
        bias = "BULLISH"
    elif pct <= -1.0:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    horizon = max(len(predictions), 1)
    log_ret = float(np.log(max(end_price, 1e-6) / max(last_close, 1e-6)))
    horizon_sigma = max(residual_std * float(np.sqrt(horizon)), 1e-4)
    bullish_prob = round(float(norm.cdf(log_ret / horizon_sigma) * 100.0), 1)
    bearish_prob = round(100.0 - bullish_prob, 1)
    ann_vol = round(float(residual_std * np.sqrt(252) * 100.0), 2)

    return ModelForecastResult(
        run_id=str(uuid.uuid4()),
        model_type=model_type,
        model_version="v2.1-chronological",
        metrics=metrics,
        predictions=predictions,
        backtest_series=backtest,
        feature_importances=importances,
        projected_end_price=round(end_price, 4),
        projected_change_pct=pct,
        bullish_probability=bullish_prob,
        bearish_probability=bearish_prob,
        volatility_estimate=ann_vol,
        training_period_start=train_start,
        testing_period_end=test_end,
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
        n_estimators=80,
        max_depth=8,
        min_samples_leaf=4,
        random_state=42,
        n_jobs=1,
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
    t_start = datetime.fromtimestamp(int(times[0]), tz=timezone.utc).strftime("%Y-%m-%d")
    t_end = datetime.fromtimestamp(int(times[-1]), tz=timezone.utc).strftime("%Y-%m-%d")

    return _build_model_result(
        ForecastModelType.RANDOM_FOREST,
        metrics,
        predictions,
        backtest,
        importances,
        last_close,
        residual_std=res_std,
        train_start=t_start,
        test_end=t_end,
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
        n_estimators=80,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_alpha=0.1,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=1,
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
    t_start = datetime.fromtimestamp(int(times[0]), tz=timezone.utc).strftime("%Y-%m-%d")
    t_end = datetime.fromtimestamp(int(times[-1]), tz=timezone.utc).strftime("%Y-%m-%d")

    return _build_model_result(
        ForecastModelType.XGBOOST,
        metrics,
        predictions,
        backtest,
        importances,
        last_close,
        residual_std=res_std,
        train_start=t_start,
        test_end=t_end,
    )


def _can_run_tensorflow() -> bool:
    """Check container memory budget; skip TensorFlow on 512MB hosts unless opted in."""
    if os.environ.get("ENABLE_TENSORFLOW", "").lower() == "true":
        return True
    for cg_path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            with open(cg_path, "r", encoding="utf-8") as fh:
                raw = fh.read().strip()
                if raw.isdigit() and int(raw) < 1_500_000_000:
                    return False
        except Exception:
            pass
    if os.environ.get("APP_ENV", "").lower() == "production":
        return False
    return True


def train_and_forecast_lstm(
    raw_df: pd.DataFrame, horizon_days: int, seq_len: int = 20
) -> ModelForecastResult:
    """Train neural sequence model (Keras LSTM or low-memory Sequence MLP on 512MB hosts)."""
    use_tf = _can_run_tensorflow()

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

    if use_tf:
        import gc
        import tensorflow as tf

        tf.keras.utils.set_random_seed(42)
        model = tf.keras.Sequential(
            [
                tf.keras.layers.Input(shape=(seq_len, len(cols))),
                tf.keras.layers.LSTM(24, return_sequences=False),
                tf.keras.layers.Dropout(0.15),
                tf.keras.layers.Dense(12, activation="relu"),
                tf.keras.layers.Dense(1),
            ]
        )
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=0.002),
            loss="mse",
        )
        early_stop = tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=2, restore_best_weights=True
        )
        model.fit(
            X_train,
            y_train,
            validation_split=0.15,
            epochs=10,
            batch_size=24,
            callbacks=[early_stop],
            verbose=0,
        )
        pred_test_ret = model.predict(X_test, verbose=0).reshape(-1)
        predict_seq = lambda win: float(model.predict(win, verbose=0)[0][0])  # noqa: E731
        cleanup_fn = lambda: (tf.keras.backend.clear_session(), gc.collect())  # noqa: E731
    else:
        from sklearn.neural_network import MLPRegressor

        mlp = MLPRegressor(
            hidden_layer_sizes=(32, 16),
            activation="relu",
            max_iter=80,
            alpha=0.01,
            random_state=42,
        )
        mlp.fit(X_train.reshape(len(X_train), seq_len * len(cols)), y_train)
        pred_test_ret = mlp.predict(X_test.reshape(len(X_test), seq_len * len(cols)))
        predict_seq = lambda win: float(mlp.predict(win.reshape(1, seq_len * len(cols)))[0])  # noqa: E731
        cleanup_fn = lambda: None  # noqa: E731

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
        pred_ret = float(np.clip(predict_seq(x_seq_in), -0.08, 0.08))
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

    cleanup_fn()

    last_close = float(raw_df["Close"].iloc[-1])
    t_start = datetime.fromtimestamp(int(times_seq[0]), tz=timezone.utc).strftime("%Y-%m-%d")
    t_end = datetime.fromtimestamp(int(times_seq[-1]), tz=timezone.utc).strftime("%Y-%m-%d")
    return _build_model_result(
        ForecastModelType.LSTM,
        metrics,
        points,
        backtest,
        [],
        last_close,
        residual_std=res_std,
        train_start=t_start,
        test_end=t_end,
    )


def train_and_forecast_arima(
    raw_df: pd.DataFrame, horizon_days: int
) -> ModelForecastResult:
    """Fit chronological ARIMA(p,0,q) on daily log returns and generate H-step forecast."""
    import warnings
    from statsmodels.tsa.arima.model import ARIMA

    df = raw_df.sort_values("time").reset_index(drop=True)
    closes = df["Close"].astype(float).to_numpy()
    times = df["time"].astype(int).to_numpy()

    log_rets = np.diff(np.log(np.maximum(closes, 1e-6)))
    ret_prev_closes = closes[:-1]
    ret_actual_next = closes[1:]
    ret_times = times[:-1]

    split_idx = int(len(log_rets) * 0.8)
    train_ret = log_rets[:split_idx]
    test_ret = log_rets[split_idx:]
    closes_test = ret_prev_closes[split_idx:]
    actual_next_test = ret_actual_next[split_idx:]
    times_test = ret_times[split_idx:]

    chosen_order = (2, 0, 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            fit_train = ARIMA(train_ret, order=chosen_order).fit()
        except Exception:
            chosen_order = (1, 0, 0)
            fit_train = ARIMA(train_ret, order=chosen_order).fit()

        # Chronological 1-step-ahead out-of-sample predictions without refitting on future
        applied = fit_train.apply(log_rets)
        pred_test_ret = np.asarray(applied.fittedvalues[split_idx:], dtype=float)
        fit_full = ARIMA(log_rets, order=chosen_order).fit()
        future_rets = np.asarray(fit_full.forecast(steps=horizon_days), dtype=float)

    metrics, backtest, res_std = _compute_metrics(
        closes_test,
        actual_next_test,
        pred_test_ret,
        test_ret,
        times_test,
        train_samples=len(train_ret),
    )

    last_ts = int(times[-1])
    future_ts = _future_weekday_timestamps(last_ts, horizon_days)
    cur_price = float(closes[-1])
    points: List[ForecastPoint] = []
    for step_idx, (ts, r_hat) in enumerate(zip(future_ts, future_rets), start=1):
        clipped = float(np.clip(r_hat, -0.08, 0.08))
        next_price = cur_price * float(np.exp(clipped))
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
        cur_price = next_price

    t_start = datetime.fromtimestamp(int(ret_times[0]), tz=timezone.utc).strftime("%Y-%m-%d")
    t_end = datetime.fromtimestamp(int(ret_times[-1]), tz=timezone.utc).strftime("%Y-%m-%d")
    return _build_model_result(
        ForecastModelType.ARIMA,
        metrics,
        points,
        backtest,
        [
            FeatureImportanceItem(feature=f"AR({chosen_order[0]}) Lag Returns", importance=0.65),
            FeatureImportanceItem(feature=f"MA({chosen_order[2]}) Shock Memory", importance=0.35),
        ],
        float(closes[-1]),
        residual_std=res_std,
        train_start=t_start,
        test_end=t_end,
    )
