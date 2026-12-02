"""Multiple Named Portfolios, Live Valuation, Sector Allocation & CSV Export routes."""

import asyncio
import csv
import io
from collections import defaultdict
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import ExchangeCode, PortfolioGroup, PortfolioHolding, User
from app.db.session import get_db_session
from app.services.market_data.catalog import clean_canonical_symbol, lookup_instrument_meta
from app.services.market_data.provider import market_data_provider

router = APIRouter(prefix="/portfolios", tags=["Multi-Portfolio Manager"])


class PortfolioCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=255)
    benchmark_symbol: str = Field(default="NIFTY50", max_length=30)
    currency: str = Field(default="INR", max_length=10)


class PortfolioHoldingUpsertRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode = ExchangeCode.NSE
    quantity: float = Field(..., gt=0)
    avg_price: float = Field(..., gt=0)
    notes: Optional[str] = Field(default=None, max_length=255)


@router.get("", response_model=List[dict])
async def list_portfolios(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[dict]:
    """List user's portfolios with live market valuation, P&L, sector allocation & benchmark."""
    res = await db.execute(
        select(PortfolioGroup)
        .where(PortfolioGroup.user_id == current_user.id)
        .order_by(desc(PortfolioGroup.created_at))
    )
    groups = list(res.scalars().all())
    output: List[dict] = []

    for g in groups:
        h_res = await db.execute(
            select(PortfolioHolding).where(PortfolioHolding.portfolio_id == g.id)
        )
        holdings = list(h_res.scalars().all())

        async def _quote_holding(h: PortfolioHolding) -> dict:
            ex = ExchangeCode(h.exchange)
            meta = lookup_instrument_meta(h.symbol, ex)
            qty = float(h.quantity)
            avg_p = float(h.avg_price)
            cost = qty * avg_p
            live_p = avg_p
            day_chg_pct = 0.0
            try:
                q = await market_data_provider.get_quote(h.symbol, ex)
                live_p = q.last_price
                day_chg_pct = q.change_percent
            except Exception:
                pass
            mkt_val = qty * live_p
            pnl = mkt_val - cost
            return {
                "id": h.id,
                "symbol": h.symbol,
                "exchange": h.exchange,
                "name": meta.name,
                "sector": meta.sector or "Other",
                "quantity": qty,
                "avg_price": avg_p,
                "last_price": round(live_p, 4),
                "day_change_percent": day_chg_pct,
                "invested_value": round(cost, 2),
                "current_value": round(mkt_val, 2),
                "unrealized_pnl": round(pnl, 2),
                "unrealized_pnl_pct": round((pnl / max(cost, 1e-6)) * 100.0, 2),
                "notes": h.notes,
            }

        enriched = list(await asyncio.gather(*(_quote_holding(h) for h in holdings)))
        total_invested = sum(x["invested_value"] for x in enriched)
        total_value = sum(x["current_value"] for x in enriched)
        total_pnl = total_value - total_invested

        sector_map: dict[str, float] = defaultdict(float)
        for x in enriched:
            sector_map[x["sector"]] += x["current_value"]

        sector_alloc = [
            {
                "sector": sec,
                "value": round(val, 2),
                "weight_pct": round((val / max(total_value, 1e-6)) * 100.0, 1),
            }
            for sec, val in sorted(sector_map.items(), key=lambda t: t[1], reverse=True)
        ]

        bench_quote = None
        try:
            bq = await market_data_provider.get_quote(g.benchmark_symbol, ExchangeCode.INDEX)
            bench_quote = {
                "symbol": bq.symbol,
                "last_price": bq.last_price,
                "change_percent": bq.change_percent,
            }
        except Exception:
            pass

        output.append(
            {
                "id": g.id,
                "name": g.name,
                "description": g.description,
                "benchmark_symbol": g.benchmark_symbol,
                "benchmark_quote": bench_quote,
                "currency": g.currency,
                "total_invested": round(total_invested, 2),
                "total_value": round(total_value, 2),
                "total_pnl": round(total_pnl, 2),
                "total_pnl_pct": round((total_pnl / max(total_invested, 1e-6)) * 100.0, 2) if total_invested else 0.0,
                "holdings": enriched,
                "sector_allocation": sector_alloc,
                "created_at": g.created_at.isoformat(),
            }
        )

    return output


@router.post("", response_model=dict)
async def create_portfolio(
    payload: PortfolioCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Create a named custom research/investment portfolio."""
    pg = PortfolioGroup(
        user_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description,
        benchmark_symbol=payload.benchmark_symbol.strip().upper(),
        currency=payload.currency.strip().upper(),
    )
    db.add(pg)
    await db.commit()
    await db.refresh(pg)
    return {"id": pg.id, "name": pg.name, "benchmark_symbol": pg.benchmark_symbol, "currency": pg.currency}


@router.post("/{portfolio_id}/holdings", response_model=dict)
async def upsert_portfolio_holding(
    portfolio_id: str,
    payload: PortfolioHoldingUpsertRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Add or update a holding in a custom portfolio."""
    pg = (
        await db.execute(
            select(PortfolioGroup).where(PortfolioGroup.id == portfolio_id, PortfolioGroup.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not pg:
        raise HTTPException(status_code=404, detail="Portfolio not found.")

    clean = clean_canonical_symbol(payload.symbol, payload.exchange)
    existing = (
        await db.execute(
            select(PortfolioHolding).where(
                PortfolioHolding.portfolio_id == portfolio_id,
                PortfolioHolding.symbol == clean,
                PortfolioHolding.exchange == payload.exchange.value,
            )
        )
    ).scalar_one_or_none()

    if existing:
        existing.quantity = Decimal(f"{payload.quantity:.4f}")
        existing.avg_price = Decimal(f"{payload.avg_price:.4f}")
        existing.notes = payload.notes
        holding = existing
    else:
        holding = PortfolioHolding(
            portfolio_id=portfolio_id,
            symbol=clean,
            exchange=payload.exchange.value,
            quantity=Decimal(f"{payload.quantity:.4f}"),
            avg_price=Decimal(f"{payload.avg_price:.4f}"),
            notes=payload.notes,
        )
        db.add(holding)
    await db.commit()
    await db.refresh(holding)
    return {"id": holding.id, "symbol": holding.symbol, "quantity": float(holding.quantity)}


@router.delete("/{portfolio_id}/holdings/{holding_id}", response_model=dict)
async def delete_portfolio_holding(
    portfolio_id: str,
    holding_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Remove a holding from a portfolio."""
    pg = (
        await db.execute(
            select(PortfolioGroup).where(PortfolioGroup.id == portfolio_id, PortfolioGroup.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not pg:
        raise HTTPException(status_code=404, detail="Portfolio not found.")
    holding = (
        await db.execute(
            select(PortfolioHolding).where(PortfolioHolding.id == holding_id, PortfolioHolding.portfolio_id == portfolio_id)
        )
    ).scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found.")
    await db.delete(holding)
    await db.commit()
    return {"deleted": True}


@router.delete("/{portfolio_id}", response_model=dict)
async def delete_portfolio(
    portfolio_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Delete a custom portfolio."""
    pg = (
        await db.execute(
            select(PortfolioGroup).where(PortfolioGroup.id == portfolio_id, PortfolioGroup.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not pg:
        raise HTTPException(status_code=404, detail="Portfolio not found.")
    await db.delete(pg)
    await db.commit()
    return {"deleted": True}


@router.get("/{portfolio_id}/export/csv")
async def export_portfolio_csv(
    portfolio_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    """Export portfolio holdings as CSV."""
    pg = (
        await db.execute(
            select(PortfolioGroup).where(PortfolioGroup.id == portfolio_id, PortfolioGroup.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not pg:
        raise HTTPException(status_code=404, detail="Portfolio not found.")

    holdings = (
        await db.execute(select(PortfolioHolding).where(PortfolioHolding.portfolio_id == pg.id))
    ).scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Portfolio", "Symbol", "Exchange", "Quantity", "AvgPrice", "Notes"])
    for h in holdings:
        writer.writerow([pg.name, h.symbol, h.exchange, float(h.quantity), float(h.avg_price), h.notes or ""])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=portfolio_{pg.name.replace(' ', '_')}.csv"},
    )
