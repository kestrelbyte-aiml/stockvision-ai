"""Pre-trade risk management rules and enforcement engine."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ExchangeCode,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    RiskRule,
    TradingAccount,
)
from app.schemas.trading import PlaceOrderRequest, RiskRuleUpdateRequest


async def get_or_create_risk_rule(
    db: AsyncSession, account: TradingAccount
) -> RiskRule:
    """Return the RiskRule for an account, creating defaults if missing."""
    res = await db.execute(
        select(RiskRule).where(RiskRule.account_id == account.id)
    )
    rule = res.scalar_one_or_none()
    if rule is None:
        rule = RiskRule(account_id=account.id)
        db.add(rule)
        await db.commit()
        await db.refresh(rule)
    return rule


async def update_risk_rule(
    db: AsyncSession, account: TradingAccount, payload: RiskRuleUpdateRequest
) -> RiskRule:
    """Update risk parameters or toggle the emergency kill switch."""
    rule = await get_or_create_risk_rule(db, account)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rule, field, value)
    await db.commit()
    await db.refresh(rule)
    return rule


async def validate_pre_trade_risk(
    db: AsyncSession,
    account: TradingAccount,
    payload: PlaceOrderRequest,
    clean_symbol: str,
    reference_price: Decimal,
    fx_rate: Decimal,
    estimated_fee_acct: Decimal,
    existing_prices_acct: Dict[Tuple[str, ExchangeCode], Decimal],
) -> None:
    """Enforce order syntax, kill switch, balance, concentration, and loss caps."""
    if payload.order_type == OrderType.LIMIT and payload.limit_price is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LIMIT orders require a positive limit_price.",
        )
    if payload.order_type == OrderType.STOP_LOSS and payload.stop_price is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="STOP_LOSS orders require a positive stop_price.",
        )

    rule = await get_or_create_risk_rule(db, account)

    if rule.kill_switch_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Emergency Kill Switch is active on this account. Disable it in Risk Settings to trade.",
        )

    if (
        rule.require_stop_loss
        and payload.side == OrderSide.BUY
        and payload.order_type != OrderType.STOP_LOSS
        and payload.stop_price is None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Risk policy requires a stop_price on BUY orders.",
        )

    # Open orders cap
    pending_count_res = await db.execute(
        select(func.count(Order.id)).where(
            Order.account_id == account.id, Order.status == OrderStatus.PENDING
        )
    )
    pending_count = int(pending_count_res.scalar() or 0)
    if pending_count >= rule.max_open_orders:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Max open orders limit ({rule.max_open_orders}) reached.",
        )

    # Load account positions for exposure, daily loss, and sell validation
    pos_res = await db.execute(
        select(Position).where(Position.account_id == account.id)
    )
    positions = list(pos_res.scalars().all())

    # Daily realized loss check (UTC date)
    today_utc = datetime.now(timezone.utc).date()
    today_net_realized = sum(
        (
            pos.realized_pnl
            for pos in positions
            if pos.updated_at.astimezone(timezone.utc).date() == today_utc
        ),
        Decimal("0.0000"),
    )
    if (
        payload.side == OrderSide.BUY
        and rule.max_daily_loss > Decimal("0")
        and today_net_realized <= -rule.max_daily_loss
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Max daily loss limit ({rule.max_daily_loss} {account.currency}) reached.",
        )

    # Effective price for notional sizing
    sizing_price = reference_price
    if payload.order_type == OrderType.LIMIT and payload.limit_price is not None:
        sizing_price = payload.limit_price
    elif payload.order_type == OrderType.STOP_LOSS and payload.stop_price is not None:
        sizing_price = payload.stop_price

    order_notional_acct = (payload.quantity * sizing_price * fx_rate).quantize(
        Decimal("0.0001")
    )

    if payload.side == OrderSide.BUY:
        total_required = order_notional_acct + estimated_fee_acct
        if account.cash_balance < total_required:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient cash balance. Required {total_required:.2f} {account.currency}, "
                    f"available {account.cash_balance:.2f} {account.currency}."
                ),
            )

        # Position concentration check
        holdings_val = Decimal("0.0000")
        target_pos_val = Decimal("0.0000")
        for pos in positions:
            if pos.quantity <= Decimal("0"):
                continue
            unit_val_acct = existing_prices_acct.get(
                (pos.symbol, pos.exchange), pos.avg_entry_price
            )
            val = pos.quantity * unit_val_acct
            holdings_val += val
            if pos.symbol == clean_symbol and pos.exchange == payload.exchange:
                target_pos_val += val

        total_equity = account.cash_balance + holdings_val
        if total_equity > Decimal("0"):
            projected_pct = (
                (target_pos_val + order_notional_acct) / total_equity
            ) * Decimal("100")
            if projected_pct > rule.max_position_pct:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Order exceeds max position concentration ({rule.max_position_pct}%). "
                        f"Projected exposure: {projected_pct:.2f}%."
                    ),
                )
    else:
        # SELL validation: prevent naked shorting and double-selling pending shares
        target_pos = next(
            (
                p
                for p in positions
                if p.symbol == clean_symbol and p.exchange == payload.exchange
            ),
            None,
        )
        held_qty = target_pos.quantity if target_pos else Decimal("0")

        pending_sell_res = await db.execute(
            select(func.coalesce(func.sum(Order.quantity), 0)).where(
                Order.account_id == account.id,
                Order.symbol == clean_symbol,
                Order.exchange == payload.exchange,
                Order.side == OrderSide.SELL,
                Order.status == OrderStatus.PENDING,
            )
        )
        committed_sell_qty = Decimal(str(pending_sell_res.scalar() or 0))
        available_to_sell = held_qty - committed_sell_qty
        if payload.quantity > available_to_sell:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient holdings to sell {payload.quantity} shares of {clean_symbol}. "
                    f"Available: {available_to_sell}."
                ),
            )
