"""Orchestration service for AI forecasting, accountability, and comparison."""

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ExchangeCode,
    ForecastEvaluation,
    ForecastModelType,
    ForecastRun,
)
from app.schemas.forecasting import (
    BestModelBySlice,
    ForecastComparisonResponse,
    ForecastEvaluationItem,
    ForecastRequest,
    ModelForecastResult,
    ModelLeaderboardRow,
    PredictionAccountabilityResponse,
    SavedForecastRunSummary,
)
from app.services.forecasting.models import (
    train_and_forecast_arima,
    train_and_forecast_lstm,
    train_and_forecast_random_forest,
    train_and_forecast_xgboost,
)
from app.services.market_data.catalog import clean_canonical_symbol
from app.services.market_data.provider import (
    MarketDataUnavailableError,
    market_data_provider,
)

FORECAST_DISCLAIMER = (
    "Probabilistic ML & statistical projections derived from verified historical OHLCV data; "
    "for educational & analytical decision support only, not financial advice."
)


async def generate_forecast_comparison(
    db: AsyncSession, payload: ForecastRequest
) -> ForecastComparisonResponse:
    """Fetch verified 2Y daily candles, train selected models, and persist runs + accountability logs."""
    clean_symbol = clean_canonical_symbol(payload.symbol, payload.exchange)

    try:
        hist = await market_data_provider.get_historical_candles(
            symbol=clean_symbol,
            exchange=payload.exchange,
            interval="1d",
            period="2y",
            indicators=set(),
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if len(hist.candles) < 120:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient verified historical bars ({len(hist.candles)}) for "
                f"{hist.provider_symbol}. At least 120 daily bars are required."
            ),
        )

    raw_df = pd.DataFrame(
        [
            {
                "time": c.time,
                "Open": c.open,
                "High": c.high,
                "Low": c.low,
                "Close": c.close,
                "Volume": c.volume,
            }
            for c in hist.candles
        ]
    )

    runners = []
    if payload.model_selection in ("ALL", "RANDOM_FOREST"):
        runners.append(
            asyncio.to_thread(
                train_and_forecast_random_forest, raw_df, payload.horizon_days
            )
        )
    if payload.model_selection in ("ALL", "XGBOOST"):
        runners.append(
            asyncio.to_thread(
                train_and_forecast_xgboost, raw_df, payload.horizon_days
            )
        )
    if payload.model_selection in ("ALL", "ARIMA"):
        runners.append(
            asyncio.to_thread(
                train_and_forecast_arima, raw_df, payload.horizon_days
            )
        )
    if payload.model_selection in ("ALL", "LSTM"):
        runners.append(
            asyncio.to_thread(
                train_and_forecast_lstm, raw_df, payload.horizon_days
            )
        )

    results: List[ModelForecastResult] = list(await asyncio.gather(*runners))

    last_bar = hist.candles[-1]
    now_utc = datetime.now(timezone.utc)

    for res in results:
        db.add(
            ForecastRun(
                id=res.run_id,
                symbol=hist.symbol,
                exchange=hist.exchange,
                timeframe="1d",
                horizon_days=payload.horizon_days,
                model_type=res.model_type,
                metrics_json=res.metrics.model_dump(),
                predictions_json={
                    "model_version": res.model_version,
                    "projected_end_price": res.projected_end_price,
                    "projected_change_pct": res.projected_change_pct,
                    "bullish_probability": res.bullish_probability,
                    "bearish_probability": res.bearish_probability,
                    "volatility_estimate": res.volatility_estimate,
                    "signal_bias": res.signal_bias,
                    "predictions": [p.model_dump() for p in res.predictions],
                },
            )
        )
    # Flush parent ForecastRun rows before inserting child ForecastEvaluation rows (PostgreSQL FK order)
    await db.flush()

    for res in results:
        if res.predictions:
            end_pt = res.predictions[-1]
            target_dt = datetime.fromtimestamp(end_pt.time, tz=timezone.utc)
            db.add(
                ForecastEvaluation(
                    forecast_run_id=res.run_id,
                    symbol=hist.symbol,
                    exchange=hist.exchange.value,
                    model_type=res.model_type.value,
                    model_version=res.model_version,
                    horizon_days=payload.horizon_days,
                    forecast_timestamp=now_utc,
                    target_date=target_dt,
                    reference_price=Decimal(str(last_bar.close)),
                    predicted_price=Decimal(str(end_pt.predicted_price)),
                    lower_bound=Decimal(str(end_pt.lower_bound)),
                    upper_bound=Decimal(str(end_pt.upper_bound)),
                    status="PENDING",
                )
            )
    await db.commit()

    recent_history = [
        {
            "time": c.time,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
        }
        for c in hist.candles[-90:]
    ]

    return ForecastComparisonResponse(
        symbol=hist.symbol,
        exchange=hist.exchange,
        provider_symbol=hist.provider_symbol,
        currency=hist.currency,
        last_close=last_bar.close,
        last_bar_time=last_bar.time,
        horizon_days=payload.horizon_days,
        source=hist.source,
        feed_type=hist.feed_type,
        disclaimer=FORECAST_DISCLAIMER,
        recent_history=recent_history,
        models=results,
    )


async def list_forecast_runs(
    db: AsyncSession,
    symbol: Optional[str] = None,
    exchange: Optional[ExchangeCode] = None,
    limit: int = 15,
) -> List[SavedForecastRunSummary]:
    """Retrieve persisted forecast runs ordered newest-first."""
    stmt = select(ForecastRun).order_by(ForecastRun.created_at.desc()).limit(limit)
    if symbol:
        clean = symbol.strip().upper().removesuffix(".NS").removesuffix(".BO")
        stmt = stmt.where(ForecastRun.symbol == clean)
    if exchange:
        stmt = stmt.where(ForecastRun.exchange == exchange)

    res = await db.execute(stmt)
    return [
        SavedForecastRunSummary(
            id=row.id,
            symbol=row.symbol,
            exchange=row.exchange,
            timeframe=row.timeframe,
            horizon_days=row.horizon_days,
            model_type=row.model_type,
            metrics=row.metrics_json,
            created_at=row.created_at,
        )
        for row in res.scalars().all()
    ]


async def evaluate_due_forecasts(db: AsyncSession) -> int:
    """Compare mature PENDING forecast records against verified realized close prices."""
    now_utc = datetime.now(timezone.utc)
    res = await db.execute(
        select(ForecastEvaluation)
        .where(
            ForecastEvaluation.status == "PENDING",
            ForecastEvaluation.target_date <= now_utc,
        )
        .limit(40)
    )
    due = list(res.scalars().all())
    if not due:
        return 0

    pairs: set[Tuple[str, str]] = {(row.symbol, row.exchange) for row in due}
    histories: Dict[Tuple[str, str], list] = {}
    for sym, ex_str in pairs:
        try:
            ex = ExchangeCode(ex_str)
            hist = await market_data_provider.get_historical_candles(
                sym, ex, interval="1d", period="3mo", indicators=set()
            )
            histories[(sym, ex_str)] = hist.candles
        except Exception:
            continue

    evaluated_count = 0
    for row in due:
        candles = histories.get((row.symbol, row.exchange))
        if not candles:
            continue
        target_ts = int(row.target_date.timestamp())
        # Select first realized bar >= target_date, or latest bar if market date rolled slightly
        matched_bar = next((c for c in candles if c.time >= target_ts - 43200), None)
        if matched_bar is None:
            continue

        actual = float(matched_bar.close)
        pred = float(row.predicted_price)
        ref = float(row.reference_price)
        abs_err = abs(actual - pred)
        pct_err = (abs_err / max(actual, 1e-6)) * 100.0
        dir_ok = ((actual - ref) * (pred - ref)) >= 0

        row.actual_price = Decimal(f"{actual:.4f}")
        row.abs_error = Decimal(f"{abs_err:.4f}")
        row.pct_error = Decimal(f"{pct_err:.4f}")
        row.direction_correct = bool(dir_ok)
        row.status = "EVALUATED"
        row.evaluated_at = now_utc
        evaluated_count += 1

    if evaluated_count > 0:
        await db.commit()
    return evaluated_count


async def get_prediction_accountability(
    db: AsyncSession,
    symbol: Optional[str] = None,
    evaluate_now: bool = False,
) -> PredictionAccountabilityResponse:
    """Build Model Comparison Leaderboard, Best-by-Stock/Horizon, and Evaluation Ledger."""
    if evaluate_now:
        await evaluate_due_forecasts(db)

    run_stmt = select(ForecastRun).order_by(desc(ForecastRun.created_at)).limit(300)
    eval_stmt = select(ForecastEvaluation).order_by(desc(ForecastEvaluation.forecast_timestamp)).limit(200)
    if symbol:
        clean = symbol.strip().upper().removesuffix(".NS").removesuffix(".BO")
        run_stmt = run_stmt.where(ForecastRun.symbol == clean)
        eval_stmt = eval_stmt.where(ForecastEvaluation.symbol == clean)

    runs = list((await db.execute(run_stmt)).scalars().all())
    evals = list((await db.execute(eval_stmt)).scalars().all())

    by_model_runs: Dict[str, List[ForecastRun]] = defaultdict(list)
    by_model_evals: Dict[str, List[ForecastEvaluation]] = defaultdict(list)
    by_stock_model: Dict[Tuple[str, str], List[dict]] = defaultdict(list)
    by_horizon_model: Dict[Tuple[int, str], List[dict]] = defaultdict(list)

    for r in runs:
        m = r.model_type.value
        by_model_runs[m].append(r)
        by_stock_model[(r.symbol, m)].append(r.metrics_json)
        by_horizon_model[(r.horizon_days, m)].append(r.metrics_json)

    for ev in evals:
        by_model_evals[ev.model_type].append(ev)

    all_models = sorted(set(by_model_runs.keys()) | set(by_model_evals.keys()) | {"RANDOM_FOREST", "XGBOOST", "ARIMA", "LSTM"})
    leaderboard: List[ModelLeaderboardRow] = []
    for m in all_models:
        m_runs = by_model_runs.get(m, [])
        m_evals = by_model_evals.get(m, [])
        done_evals = [e for e in m_evals if e.status == "EVALUATED"]
        pending_evals = [e for e in m_evals if e.status == "PENDING"]
        if not m_runs and not m_evals:
            continue

        maes = [float(r.metrics_json.get("mae", 0.0)) for r in m_runs if "mae" in r.metrics_json]
        rmses = [float(r.metrics_json.get("rmse", 0.0)) for r in m_runs if "rmse" in r.metrics_json]
        mapes = [float(r.metrics_json.get("mape", 0.0)) for r in m_runs if "mape" in r.metrics_json]
        dirs = [float(r.metrics_json.get("directional_accuracy", 0.0)) for r in m_runs if "directional_accuracy" in r.metrics_json]
        hits = [1.0 if e.direction_correct else 0.0 for e in done_evals if e.direction_correct is not None]

        leaderboard.append(
            ModelLeaderboardRow(
                model_type=m,
                total_runs=len(m_runs),
                evaluated_runs=len(done_evals),
                pending_runs=len(pending_evals),
                avg_mae=round(float(np.mean(maes)), 4) if maes else None,
                avg_rmse=round(float(np.mean(rmses)), 4) if rmses else None,
                avg_mape=round(float(np.mean(mapes)), 2) if mapes else None,
                avg_directional_accuracy=round(float(np.mean(dirs)), 2) if dirs else None,
                realized_hit_rate_pct=round(float(np.mean(hits) * 100.0), 1) if hits else None,
            )
        )
    leaderboard.sort(
        key=lambda row: (
            row.avg_directional_accuracy if row.avg_directional_accuracy is not None else -1.0,
            -(row.avg_mape if row.avg_mape is not None else 9999.0),
        ),
        reverse=True,
    )

    # Best by stock
    best_by_stock_map: Dict[str, List[Tuple[str, float, float, int]]] = defaultdict(list)
    for (sym, m), metrics_list in by_stock_model.items():
        avg_mape = float(np.mean([float(x.get("mape", 99.0)) for x in metrics_list]))
        avg_dir = float(np.mean([float(x.get("directional_accuracy", 0.0)) for x in metrics_list]))
        best_by_stock_map[sym].append((m, avg_mape, avg_dir, len(metrics_list)))

    best_by_stock: List[BestModelBySlice] = []
    for sym, entries in best_by_stock_map.items():
        winner = min(entries, key=lambda t: (t[1], -t[2]))
        best_by_stock.append(
            BestModelBySlice(
                slice_key=sym,
                best_model=winner[0],
                avg_mape=round(winner[1], 2),
                directional_accuracy=round(winner[2], 2),
                run_count=winner[3],
            )
        )

    best_by_horizon_map: Dict[int, List[Tuple[str, float, float, int]]] = defaultdict(list)
    for (h, m), metrics_list in by_horizon_model.items():
        avg_mape = float(np.mean([float(x.get("mape", 99.0)) for x in metrics_list]))
        avg_dir = float(np.mean([float(x.get("directional_accuracy", 0.0)) for x in metrics_list]))
        best_by_horizon_map[h].append((m, avg_mape, avg_dir, len(metrics_list)))

    best_by_horizon: List[BestModelBySlice] = []
    for h, entries in sorted(best_by_horizon_map.items()):
        winner = min(entries, key=lambda t: (t[1], -t[2]))
        best_by_horizon.append(
            BestModelBySlice(
                slice_key=f"{h}-Day Horizon",
                best_model=winner[0],
                avg_mape=round(winner[1], 2),
                directional_accuracy=round(winner[2], 2),
                run_count=winner[3],
            )
        )

    eval_items = [
        ForecastEvaluationItem(
            id=e.id,
            forecast_run_id=e.forecast_run_id,
            symbol=e.symbol,
            exchange=e.exchange,
            model_type=e.model_type,
            model_version=e.model_version,
            horizon_days=e.horizon_days,
            forecast_timestamp=e.forecast_timestamp,
            target_date=e.target_date,
            reference_price=float(e.reference_price),
            predicted_price=float(e.predicted_price),
            lower_bound=float(e.lower_bound),
            upper_bound=float(e.upper_bound),
            actual_price=float(e.actual_price) if e.actual_price is not None else None,
            abs_error=float(e.abs_error) if e.abs_error is not None else None,
            pct_error=float(e.pct_error) if e.pct_error is not None else None,
            direction_correct=e.direction_correct,
            status=e.status,
            evaluated_at=e.evaluated_at,
        )
        for e in evals
    ]

    return PredictionAccountabilityResponse(
        leaderboard=leaderboard,
        best_by_stock=best_by_stock,
        best_by_horizon=best_by_horizon,
        evaluations=eval_items,
    )
