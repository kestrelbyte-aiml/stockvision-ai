"""Paper (Demo) trading, portfolio valuation, and trade history routes."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_active_account, get_current_user
from app.db.models import TradingAccount, User
from app.db.session import get_db_session
from app.schemas.accounts import TradingAccountResponse
from app.schemas.trading import (
    OrderExecutionResponse,
    OrderResponse,
    PlaceOrderRequest,
    PortfolioSummaryResponse,
    TradeFillResponse,
)
from app.services.account_service import serialize_account
from app.services.trading.paper_engine import (
    cancel_pending_order,
    evaluate_pending_orders,
    get_portfolio_summary,
    list_account_orders,
    list_account_trades,
    reset_demo_account,
    submit_paper_order,
)

router = APIRouter(prefix="/trading", tags=["Demo Trading & Portfolio"])


@router.post("/orders", response_model=OrderExecutionResponse)
async def place_order(
    payload: PlaceOrderRequest,
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> OrderExecutionResponse:
    """Submit a Market, Limit, or Stop-Loss order on the active DEMO account."""
    return await submit_paper_order(db, active_account, payload)


@router.get("/orders", response_model=List[OrderResponse])
async def get_orders(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> List[OrderResponse]:
    """List orders belonging strictly to the active trading account."""
    return await list_account_orders(db, active_account)


@router.post("/orders/evaluate", response_model=List[OrderResponse])
async def evaluate_orders(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> List[OrderResponse]:
    """Evaluate pending Limit/Stop orders against current verified market prices."""
    return await evaluate_pending_orders(db, active_account)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: str,
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> OrderResponse:
    """Cancel a PENDING order on the active trading account."""
    return await cancel_pending_order(db, active_account, order_id)


@router.get("/trades", response_model=List[TradeFillResponse])
async def get_trades(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> List[TradeFillResponse]:
    """List immutable execution fills for the active trading account."""
    return await list_account_trades(db, active_account)


@router.get("/portfolio", response_model=PortfolioSummaryResponse)
async def get_portfolio(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> PortfolioSummaryResponse:
    """Return live portfolio valuation, open positions, and realized/unrealized P&L."""
    return await get_portfolio_summary(db, active_account)


@router.post("/demo/reset", response_model=TradingAccountResponse)
async def reset_demo(
    active_account: TradingAccount = Depends(get_active_account),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> TradingAccountResponse:
    """Reset the DEMO paper trading account back to ₹10,00,000 virtual cash."""
    updated = await reset_demo_account(db, active_account)
    return serialize_account(updated, current_user.active_account_id)
