"""Trading Journal & Performance Analytics routes with CSV export."""

import csv
import io
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, Order, OrderStatus, TradingAccount, TradingJournalEntry, User
from app.db.session import get_db_session
from app.services.market_data.catalog import clean_canonical_symbol

router = APIRouter(prefix="/journal", tags=["Trading Journal & Analytics"])


class JournalEntryCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode = ExchangeCode.NSE
    side: Literal["BUY", "SELL"] = "BUY"
    quantity: float = Field(..., gt=0)
    entry_price: float = Field(..., gt=0)
    exit_price: Optional[float] = Field(default=None, gt=0)
    realized_pnl: Optional[float] = None
    strategy_tag: Optional[str] = Field(default="Discretionary", max_length=60)
    emotion_tag: Optional[str] = Field(default="Disciplined", max_length=40)
    setup_notes: Optional[str] = None
    lessons_learned: Optional[str] = None
    trade_date: Optional[datetime] = None


def _compute_realized_pnl(payload: JournalEntryCreate) -> Optional[float]:
    if payload.realized_pnl is not None:
        return round(payload.realized_pnl, 4)
    if payload.exit_price is not None:
        diff = (payload.exit_price - payload.entry_price) if payload.side == "BUY" else (payload.entry_price - payload.exit_price)
        return round(diff * payload.quantity, 4)
    return None


@router.get("", response_model=dict)
async def get_trading_journal(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """List user's trading journal entries and compute real performance analytics."""
    res = await db.execute(
        select(TradingJournalEntry)
        .where(TradingJournalEntry.user_id == current_user.id)
        .order_by(desc(TradingJournalEntry.trade_date))
    )
    entries = list(res.scalars().all())

    closed = [e for e in entries if e.realized_pnl is not None]
    pnls = [float(e.realized_pnl) for e in closed]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]

    win_rate = (len(wins) / len(closed) * 100.0) if closed else 0.0
    avg_win = (sum(wins) / len(wins)) if wins else 0.0
    avg_loss = (abs(sum(losses)) / len(losses)) if losses else 0.0
    profit_factor = (sum(wins) / abs(sum(losses))) if losses else (9.99 if wins else 0.0)
    rr_ratio = (avg_win / avg_loss) if avg_loss > 0 else 0.0

    monthly: dict[str, float] = defaultdict(float)
    by_strategy: dict[str, dict] = defaultdict(lambda: {"trades": 0, "pnl": 0.0, "wins": 0})
    for e in closed:
        mk = e.trade_date.strftime("%Y-%m")
        val = float(e.realized_pnl or 0)
        monthly[mk] += val
        st = e.strategy_tag or "Unspecified"
        by_strategy[st]["trades"] += 1
        by_strategy[st]["pnl"] += val
        if val > 0:
            by_strategy[st]["wins"] += 1

    return {
        "analytics": {
            "total_entries": len(entries),
            "closed_trades": len(closed),
            "total_realized_pnl": round(sum(pnls), 2),
            "win_rate_pct": round(win_rate, 1),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "risk_reward_ratio": round(rr_ratio, 2),
            "profit_factor": round(profit_factor, 2),
            "monthly_pnl": [{"month": k, "pnl": round(v, 2)} for k, v in sorted(monthly.items())],
            "strategy_breakdown": [
                {
                    "strategy": k,
                    "trades": v["trades"],
                    "win_rate_pct": round((v["wins"] / v["trades"]) * 100.0, 1),
                    "total_pnl": round(v["pnl"], 2),
                }
                for k, v in by_strategy.items()
            ],
        },
        "entries": [
            {
                "id": e.id,
                "symbol": e.symbol,
                "exchange": e.exchange,
                "side": e.side,
                "quantity": float(e.quantity),
                "entry_price": float(e.entry_price),
                "exit_price": float(e.exit_price) if e.exit_price is not None else None,
                "realized_pnl": float(e.realized_pnl) if e.realized_pnl is not None else None,
                "strategy_tag": e.strategy_tag,
                "emotion_tag": e.emotion_tag,
                "setup_notes": e.setup_notes,
                "lessons_learned": e.lessons_learned,
                "trade_date": e.trade_date.isoformat(),
            }
            for e in entries
        ],
    }


@router.post("", response_model=dict)
async def create_journal_entry(
    payload: JournalEntryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Record a new trade journal entry."""
    clean = clean_canonical_symbol(payload.symbol, payload.exchange)
    pnl = _compute_realized_pnl(payload)
    entry = TradingJournalEntry(
        user_id=current_user.id,
        account_id=current_user.active_account_id,
        symbol=clean,
        exchange=payload.exchange.value,
        side=payload.side,
        quantity=Decimal(f"{payload.quantity:.4f}"),
        entry_price=Decimal(f"{payload.entry_price:.4f}"),
        exit_price=Decimal(f"{payload.exit_price:.4f}") if payload.exit_price is not None else None,
        realized_pnl=Decimal(f"{pnl:.4f}") if pnl is not None else None,
        strategy_tag=payload.strategy_tag,
        emotion_tag=payload.emotion_tag,
        setup_notes=payload.setup_notes,
        lessons_learned=payload.lessons_learned,
        trade_date=payload.trade_date or datetime.now(timezone.utc),
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return {"id": entry.id, "symbol": entry.symbol, "realized_pnl": float(entry.realized_pnl) if entry.realized_pnl is not None else None}


@router.post("/sync-filled-orders", response_model=dict)
async def sync_filled_orders_to_journal(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Import filled DEMO/LIVE orders that have not yet been logged in the trading journal."""
    acc_ids = list(
        (await db.execute(select(TradingAccount.id).where(TradingAccount.user_id == current_user.id))).scalars().all()
    )
    if not acc_ids:
        return {"imported": 0}

    orders = list(
        (
            await db.execute(
                select(Order)
                .where(Order.account_id.in_(acc_ids), Order.status == OrderStatus.FILLED)
                .order_by(desc(Order.created_at))
                .limit(30)
            )
        )
        .scalars()
        .all()
    )
    existing_notes = set(
        (
            await db.execute(
                select(TradingJournalEntry.setup_notes).where(TradingJournalEntry.user_id == current_user.id)
            )
        )
        .scalars()
        .all()
    )

    imported = 0
    for ord_row in orders:
        marker = f"[OrderRef:{ord_row.id}]"
        if any(note and marker in note for note in existing_notes):
            continue
        px = float(ord_row.limit_price or ord_row.stop_price or 1.0)
        db.add(
            TradingJournalEntry(
                user_id=current_user.id,
                account_id=ord_row.account_id,
                symbol=ord_row.symbol,
                exchange=ord_row.exchange.value,
                side=ord_row.side.value,
                quantity=ord_row.quantity,
                entry_price=Decimal(f"{px:.4f}"),
                strategy_tag=f"{ord_row.account_type.value} Execution",
                emotion_tag="Automated Sync",
                setup_notes=f"{marker} {ord_row.order_type.value} order synced from execution ledger.",
                trade_date=ord_row.created_at,
            )
        )
        imported += 1

    if imported:
        await db.commit()
    return {"imported": imported}


@router.delete("/{entry_id}", response_model=dict)
async def delete_journal_entry(
    entry_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Delete a journal entry owned by current user."""
    res = await db.execute(
        select(TradingJournalEntry).where(
            TradingJournalEntry.id == entry_id, TradingJournalEntry.user_id == current_user.id
        )
    )
    entry = res.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    await db.delete(entry)
    await db.commit()
    return {"deleted": True, "id": entry_id}


@router.get("/export/csv")
async def export_journal_csv(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    """Export trading journal history as CSV."""
    res = await db.execute(
        select(TradingJournalEntry)
        .where(TradingJournalEntry.user_id == current_user.id)
        .order_by(desc(TradingJournalEntry.trade_date))
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Date", "Symbol", "Exchange", "Side", "Quantity", "EntryPrice", "ExitPrice", "RealizedPnL", "Strategy", "Emotion", "SetupNotes", "Lessons"]
    )
    for e in res.scalars().all():
        writer.writerow(
            [
                e.trade_date.isoformat(),
                e.symbol,
                e.exchange,
                e.side,
                float(e.quantity),
                float(e.entry_price),
                float(e.exit_price) if e.exit_price is not None else "",
                float(e.realized_pnl) if e.realized_pnl is not None else "",
                e.strategy_tag or "",
                e.emotion_tag or "",
                e.setup_notes or "",
                e.lessons_learned or "",
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=stockvision_trading_journal.csv"},
    )
