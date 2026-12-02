"""Saved Chart Studio layouts persistence routes."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import SavedChartLayout, User
from app.db.session import get_db_session

router = APIRouter(prefix="/charts", tags=["Chart Studio Layouts"])


class ChartLayoutSaveRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: str = Field(default="NSE", max_length=20)
    interval: str = Field(default="1d", max_length=10)
    period: str = Field(default="6mo", max_length=10)
    chart_type: str = Field(default="CANDLESTICK", max_length=20)
    config: Dict[str, Any] = Field(default_factory=dict)


@router.get("/layouts", response_model=List[dict])
async def list_chart_layouts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[dict]:
    """List Chart Studio layouts saved by the authenticated user."""
    res = await db.execute(
        select(SavedChartLayout)
        .where(SavedChartLayout.user_id == current_user.id)
        .order_by(desc(SavedChartLayout.created_at))
        .limit(20)
    )
    return [
        {
            "id": l.id,
            "name": l.name,
            "symbol": l.symbol,
            "exchange": l.exchange,
            "interval": l.interval,
            "period": l.period,
            "chart_type": l.chart_type,
            "config": l.config_json,
            "created_at": l.created_at.isoformat(),
        }
        for l in res.scalars().all()
    ]


@router.post("/layouts", response_model=dict)
async def save_chart_layout(
    payload: ChartLayoutSaveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Save current Chart Studio indicators, series type, and overlays."""
    layout = SavedChartLayout(
        user_id=current_user.id,
        name=payload.name.strip(),
        symbol=payload.symbol.strip().upper(),
        exchange=payload.exchange.strip().upper(),
        interval=payload.interval,
        period=payload.period,
        chart_type=payload.chart_type,
        config_json=payload.config,
    )
    db.add(layout)
    await db.commit()
    await db.refresh(layout)
    return {
        "id": layout.id,
        "name": layout.name,
        "symbol": layout.symbol,
        "exchange": layout.exchange,
        "interval": layout.interval,
        "period": layout.period,
        "chart_type": layout.chart_type,
        "config": layout.config_json,
        "created_at": layout.created_at.isoformat(),
    }


@router.delete("/layouts/{layout_id}", response_model=dict)
async def delete_chart_layout(
    layout_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Delete a saved Chart Studio layout."""
    res = await db.execute(
        select(SavedChartLayout).where(
            SavedChartLayout.id == layout_id, SavedChartLayout.user_id == current_user.id
        )
    )
    layout = res.scalar_one_or_none()
    if not layout:
        raise HTTPException(status_code=404, detail="Saved layout not found.")
    await db.delete(layout)
    await db.commit()
    return {"deleted": True, "id": layout_id}
