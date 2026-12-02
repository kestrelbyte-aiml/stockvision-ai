"""Smart Price/Indicator/Forecast Alerts & Notification Centre routes."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, ForecastRun, Notification, PriceAlert, User
from app.db.session import get_db_session
from app.services.market_data.catalog import clean_canonical_symbol
from app.services.market_data.provider import market_data_provider

router = APIRouter(tags=["Alerts & Notifications"])


class AlertCreateRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode = ExchangeCode.NSE
    condition_type: Literal[
        "PRICE_ABOVE",
        "PRICE_BELOW",
        "PCT_CHANGE_ABOVE",
        "RSI_OVERSOLD",
        "RSI_OVERBOUGHT",
        "AI_BULLISH",
    ] = "PRICE_ABOVE"
    threshold_value: float = Field(..., ge=0.0)
    note: Optional[str] = Field(default=None, max_length=255)


@router.get("/alerts", response_model=List[dict])
async def list_alerts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[dict]:
    """List all alerts created by the authenticated user."""
    res = await db.execute(
        select(PriceAlert)
        .where(PriceAlert.user_id == current_user.id)
        .order_by(desc(PriceAlert.created_at))
    )
    return [
        {
            "id": a.id,
            "symbol": a.symbol,
            "exchange": a.exchange,
            "condition_type": a.condition_type,
            "threshold_value": float(a.threshold_value),
            "note": a.note,
            "is_active": a.is_active,
            "triggered_count": a.triggered_count,
            "last_triggered_at": a.last_triggered_at.isoformat() if a.last_triggered_at else None,
            "created_at": a.created_at.isoformat(),
        }
        for a in res.scalars().all()
    ]


@router.post("/alerts", response_model=dict)
async def create_alert(
    payload: AlertCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Create a persistent market/indicator/forecast alert rule."""
    clean = clean_canonical_symbol(payload.symbol, payload.exchange)
    alert = PriceAlert(
        user_id=current_user.id,
        symbol=clean,
        exchange=payload.exchange.value,
        condition_type=payload.condition_type,
        threshold_value=Decimal(f"{payload.threshold_value:.4f}"),
        note=payload.note,
        is_active=True,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return {
        "id": alert.id,
        "symbol": alert.symbol,
        "exchange": alert.exchange,
        "condition_type": alert.condition_type,
        "threshold_value": float(alert.threshold_value),
        "note": alert.note,
        "is_active": alert.is_active,
        "triggered_count": alert.triggered_count,
        "created_at": alert.created_at.isoformat(),
    }


@router.patch("/alerts/{alert_id}/toggle", response_model=dict)
async def toggle_alert(
    alert_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Pause or resume an alert rule."""
    res = await db.execute(
        select(PriceAlert).where(PriceAlert.id == alert_id, PriceAlert.user_id == current_user.id)
    )
    alert = res.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_active = not alert.is_active
    await db.commit()
    return {"id": alert.id, "is_active": alert.is_active}


@router.delete("/alerts/{alert_id}", response_model=dict)
async def delete_alert(
    alert_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Delete an alert rule."""
    res = await db.execute(
        select(PriceAlert).where(PriceAlert.id == alert_id, PriceAlert.user_id == current_user.id)
    )
    alert = res.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    await db.delete(alert)
    await db.commit()
    return {"deleted": True, "id": alert_id}


@router.post("/alerts/evaluate", response_model=dict)
async def evaluate_user_alerts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Check active user alerts against verified quotes, RSI, and forecasts; emit notifications."""
    res = await db.execute(
        select(PriceAlert).where(PriceAlert.user_id == current_user.id, PriceAlert.is_active.is_(True))
    )
    alerts = list(res.scalars().all())
    triggered: List[dict] = []
    now_utc = datetime.now(timezone.utc)

    for a in alerts:
        try:
            ex = ExchangeCode(a.exchange)
            thr = float(a.threshold_value)
            matched = False
            msg = ""

            if a.condition_type in ("PRICE_ABOVE", "PRICE_BELOW", "PCT_CHANGE_ABOVE"):
                q = await market_data_provider.get_quote(a.symbol, ex)
                if a.condition_type == "PRICE_ABOVE" and q.last_price >= thr:
                    matched = True
                    msg = f"{a.symbol} ({ex.value}) traded at {q.currency} {q.last_price:,.2f} (>= {thr:,.2f})."
                elif a.condition_type == "PRICE_BELOW" and q.last_price <= thr:
                    matched = True
                    msg = f"{a.symbol} ({ex.value}) traded at {q.currency} {q.last_price:,.2f} (<= {thr:,.2f})."
                elif a.condition_type == "PCT_CHANGE_ABOVE" and abs(q.change_percent) >= thr:
                    matched = True
                    msg = f"{a.symbol} ({ex.value}) moved {q.change_percent:+.2f}% today (threshold >= {thr:.2f}%)."
            elif a.condition_type in ("RSI_OVERSOLD", "RSI_OVERBOUGHT"):
                hist = await market_data_provider.get_historical_candles(
                    a.symbol, ex, interval="1d", period="3mo", indicators={"rsi14"}
                )
                rsi_val = next((p.value for p in reversed(hist.indicators.rsi14) if p.value is not None), None)
                if rsi_val is not None:
                    if a.condition_type == "RSI_OVERSOLD" and rsi_val <= thr:
                        matched = True
                        msg = f"{a.symbol} RSI-14 is {rsi_val:.1f} (<= {thr:.1f} oversold threshold)."
                    elif a.condition_type == "RSI_OVERBOUGHT" and rsi_val >= thr:
                        matched = True
                        msg = f"{a.symbol} RSI-14 is {rsi_val:.1f} (>= {thr:.1f} overbought threshold)."
            elif a.condition_type == "AI_BULLISH":
                fc = (
                    await db.execute(
                        select(ForecastRun)
                        .where(ForecastRun.symbol == a.symbol, ForecastRun.exchange == ex)
                        .order_by(desc(ForecastRun.created_at))
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if fc and float(fc.predictions_json.get("projected_change_pct", 0.0)) >= thr:
                    matched = True
                    chg = float(fc.predictions_json.get("projected_change_pct", 0.0))
                    msg = f"{a.symbol} latest {fc.model_type.value} forecast projects {chg:+.2f}% upside (>= {thr:.2f}%)."

            if matched:
                a.triggered_count += 1
                a.last_triggered_at = now_utc
                notif = Notification(
                    user_id=current_user.id,
                    alert_id=a.id,
                    category="ALERT",
                    symbol=a.symbol,
                    title=f"Alert Triggered: {a.symbol} ({a.condition_type})",
                    message=msg,
                    is_read=False,
                )
                db.add(notif)
                triggered.append({"alert_id": a.id, "symbol": a.symbol, "message": msg})
        except Exception:
            continue

    if triggered:
        await db.commit()
    return {"checked": len(alerts), "triggered_count": len(triggered), "triggered": triggered}


@router.get("/notifications", response_model=dict)
async def list_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Return user's notification inbox and unread badge count."""
    res = await db.execute(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(desc(Notification.created_at))
        .limit(40)
    )
    items = list(res.scalars().all())
    unread = sum(1 for n in items if not n.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": n.id,
                "category": n.category,
                "symbol": n.symbol,
                "title": n.title,
                "message": n.message,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }


@router.post("/notifications/read-all", response_model=dict)
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Mark all notifications read for current user."""
    await db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    await db.commit()
    return {"ok": True}


@router.post("/notifications/{notif_id}/read", response_model=dict)
async def mark_notification_read(
    notif_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Mark a single notification read."""
    res = await db.execute(
        select(Notification).where(Notification.id == notif_id, Notification.user_id == current_user.id)
    )
    n = res.scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    await db.commit()
    return {"id": n.id, "is_read": True}
