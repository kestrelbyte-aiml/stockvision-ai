"""Paper (Demo) trading execution engine, portfolio valuation, and trade history."""

import asyncio
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AccountType,
    ExchangeCode,
    LedgerTransaction,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    Trade,
    TradingAccount,
)
from app.schemas.trading import (
    OrderExecutionResponse,
    OrderResponse,
    PlaceOrderRequest,
    PortfolioPositionResponse,
    PortfolioSummaryResponse,
    TradeFillResponse,
)
from app.services.market_data.catalog import clean_canonical_symbol, infer_currency
from app.services.market_data.provider import (
    MarketDataUnavailableError,
    market_data_provider,
)
from app.services.trading.risk_service import validate_pre_trade_risk

PAPER_FEE_RATE = Decimal("0.0003")
INITIAL_DEMO_CASH = Decimal("1000000.0000")


def _clean_symbol(symbol: str, exchange: Optional[ExchangeCode] = None) -> str:
    return clean_canonical_symbol(symbol, exchange)


def _should_fill_immediately(
    order_type: OrderType,
    side: OrderSide,
    market_price: Decimal,
    limit_price: Optional[Decimal],
    stop_price: Optional[Decimal],
) -> bool:
    if order_type == OrderType.MARKET:
        return True
    if order_type == OrderType.LIMIT and limit_price is not None:
        return (
            market_price <= limit_price
            if side == OrderSide.BUY
            else market_price >= limit_price
        )
    if order_type == OrderType.STOP_LOSS and stop_price is not None:
        return (
            market_price >= stop_price
            if side == OrderSide.BUY
            else market_price <= stop_price
        )
    return False


def _enforce_demo_account(account: TradingAccount) -> None:
    if account.account_type != AccountType.DEMO:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Live broker execution is not enabled until Phase 7. "
                "Switch to your isolated DEMO account to place virtual trades."
            ),
        )


async def _apply_fill(
    db: AsyncSession,
    account: TradingAccount,
    order: Order,
    fill_price_native: Decimal,
    fx_rate: Decimal,
) -> Trade:
    """Atomically execute a fill on cash balance, Position, Trade, and Ledger."""
    notional_acct = (order.quantity * fill_price_native * fx_rate).quantize(
        Decimal("0.0001")
    )
    fee_acct = (notional_acct * PAPER_FEE_RATE).quantize(Decimal("0.0001"))

    pos_res = await db.execute(
        select(Position).where(
            Position.account_id == account.id,
            Position.symbol == order.symbol,
            Position.exchange == order.exchange,
        )
    )
    position = pos_res.scalar_one_or_none()

    if order.side == OrderSide.BUY:
        total_debit = notional_acct + fee_acct
        if account.cash_balance < total_debit:
            raise ValueError("Insufficient cash balance at execution time.")

        account.cash_balance = (account.cash_balance - total_debit).quantize(
            Decimal("0.0001")
        )
        if position is None:
            position = Position(
                account_id=account.id,
                symbol=order.symbol,
                exchange=order.exchange,
                quantity=order.quantity,
                avg_entry_price=fill_price_native,
                realized_pnl=Decimal("0.0000"),
            )
            db.add(position)
        else:
            new_qty = position.quantity + order.quantity
            total_cost_native = (position.quantity * position.avg_entry_price) + (
                order.quantity * fill_price_native
            )
            position.avg_entry_price = (total_cost_native / new_qty).quantize(
                Decimal("0.0001")
            )
            position.quantity = new_qty

        ledger_entry = LedgerTransaction(
            account_id=account.id,
            entry_type="PAPER_BUY_DEBIT",
            amount=-total_debit,
            balance_after=account.cash_balance,
            reference_id=order.id,
            description=(
                f"Paper BUY {order.quantity} {order.symbol} ({order.exchange.value}) "
                f"@ {fill_price_native} (fee {fee_acct} {account.currency})"
            ),
        )
    else:
        if position is None or position.quantity < order.quantity:
            raise ValueError("Insufficient holdings at execution time.")

        net_credit = (notional_acct - fee_acct).quantize(Decimal("0.0001"))
        realized_delta = (
            (fill_price_native - position.avg_entry_price) * order.quantity * fx_rate
            - fee_acct
        ).quantize(Decimal("0.0001"))

        account.cash_balance = (account.cash_balance + net_credit).quantize(
            Decimal("0.0001")
        )
        position.quantity = (position.quantity - order.quantity).quantize(
            Decimal("0.0001")
        )
        position.realized_pnl = (position.realized_pnl + realized_delta).quantize(
            Decimal("0.0001")
        )

        ledger_entry = LedgerTransaction(
            account_id=account.id,
            entry_type="PAPER_SELL_CREDIT",
            amount=net_credit,
            balance_after=account.cash_balance,
            reference_id=order.id,
            description=(
                f"Paper SELL {order.quantity} {order.symbol} ({order.exchange.value}) "
                f"@ {fill_price_native} (P&L {realized_delta:+} {account.currency})"
            ),
        )

    order.status = OrderStatus.FILLED
    trade = Trade(
        order_id=order.id,
        account_id=account.id,
        executed_price=fill_price_native,
        executed_qty=order.quantity,
        fees=fee_acct,
    )
    db.add(trade)
    db.add(ledger_entry)
    return trade


async def submit_paper_order(
    db: AsyncSession, account: TradingAccount, payload: PlaceOrderRequest
) -> OrderExecutionResponse:
    """Validate and execute or queue a paper order strictly on a DEMO account."""
    _enforce_demo_account(account)
    clean_sym = _clean_symbol(payload.symbol, payload.exchange)

    try:
        quote = await market_data_provider.get_quote(clean_sym, payload.exchange)
        fx_rate_float = await market_data_provider.get_fx_rate(
            quote.currency, account.currency
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    ref_price = Decimal(str(quote.last_price)).quantize(Decimal("0.0001"))
    fx_rate = Decimal(str(fx_rate_float)).quantize(Decimal("0.0001"))
    est_notional_acct = (payload.quantity * ref_price * fx_rate).quantize(
        Decimal("0.0001")
    )
    est_fee_acct = (est_notional_acct * PAPER_FEE_RATE).quantize(Decimal("0.0001"))

    # Snapshot approximate account-currency prices for existing open positions
    existing_prices_acct: Dict[Tuple[str, ExchangeCode], Decimal] = {
        (clean_sym, payload.exchange): (ref_price * fx_rate).quantize(Decimal("0.0001"))
    }
    pos_res = await db.execute(
        select(Position).where(
            Position.account_id == account.id, Position.quantity > Decimal("0")
        )
    )
    for pos in pos_res.scalars().all():
        key = (pos.symbol, pos.exchange)
        if key not in existing_prices_acct:
            try:
                pq = await market_data_provider.get_quote(pos.symbol, pos.exchange)
                pfx = Decimal(
                    str(
                        await market_data_provider.get_fx_rate(
                            pq.currency, account.currency
                        )
                    )
                )
                existing_prices_acct[key] = (
                    Decimal(str(pq.last_price)) * pfx
                ).quantize(Decimal("0.0001"))
            except Exception:
                existing_prices_acct[key] = pos.avg_entry_price

    await validate_pre_trade_risk(
        db=db,
        account=account,
        payload=payload,
        clean_symbol=clean_sym,
        reference_price=ref_price,
        fx_rate=fx_rate,
        estimated_fee_acct=est_fee_acct,
        existing_prices_acct=existing_prices_acct,
    )

    order = Order(
        account_id=account.id,
        account_type=AccountType.DEMO,
        symbol=clean_sym,
        exchange=payload.exchange,
        side=payload.side,
        order_type=payload.order_type,
        quantity=payload.quantity.quantize(Decimal("0.0001")),
        limit_price=payload.limit_price.quantize(Decimal("0.0001"))
        if payload.limit_price is not None
        else None,
        stop_price=payload.stop_price.quantize(Decimal("0.0001"))
        if payload.stop_price is not None
        else None,
        status=OrderStatus.PENDING,
    )
    db.add(order)
    await db.flush()

    trade: Optional[Trade] = None
    if _should_fill_immediately(
        payload.order_type,
        payload.side,
        ref_price,
        order.limit_price,
        order.stop_price,
    ):
        trade = await _apply_fill(db, account, order, ref_price, fx_rate)
        message = (
            f"Filled {order.side.value} {order.quantity} {order.symbol} "
            f"@ {ref_price} {quote.currency}."
        )
    else:
        message = (
            f"Queued {order.order_type.value} {order.side.value} order for "
            f"{order.quantity} {order.symbol} (current price {ref_price} {quote.currency})."
        )

    await db.commit()
    await db.refresh(order)
    await db.refresh(account)
    if trade is not None:
        await db.refresh(trade)

    return OrderExecutionResponse(
        order=OrderResponse.model_validate(order),
        trade=(
            TradeFillResponse(
                id=trade.id,
                order_id=trade.order_id,
                account_id=trade.account_id,
                symbol=order.symbol,
                exchange=order.exchange,
                side=order.side,
                order_type=order.order_type,
                executed_price=trade.executed_price,
                executed_qty=trade.executed_qty,
                fees=trade.fees,
                executed_at=trade.executed_at,
            )
            if trade
            else None
        ),
        reference_price=ref_price,
        quote_source=f"{quote.source} ({quote.feed_type})",
        cash_balance_after=account.cash_balance,
        message=message,
    )


async def evaluate_pending_orders(
    db: AsyncSession, account: TradingAccount
) -> List[OrderResponse]:
    """Re-evaluate PENDING Limit/Stop orders against current verified quotes."""
    _enforce_demo_account(account)
    res = await db.execute(
        select(Order)
        .where(Order.account_id == account.id, Order.status == OrderStatus.PENDING)
        .order_by(Order.created_at.asc())
    )
    pending_orders = list(res.scalars().all())
    if not pending_orders:
        return []

    updated: List[Order] = []
    for order in pending_orders:
        try:
            quote = await market_data_provider.get_quote(order.symbol, order.exchange)
            fx_rate = Decimal(
                str(
                    await market_data_provider.get_fx_rate(
                        quote.currency, account.currency
                    )
                )
            ).quantize(Decimal("0.0001"))
        except MarketDataUnavailableError:
            continue

        market_price = Decimal(str(quote.last_price)).quantize(Decimal("0.0001"))
        if _should_fill_immediately(
            order.order_type,
            order.side,
            market_price,
            order.limit_price,
            order.stop_price,
        ):
            try:
                await _apply_fill(db, account, order, market_price, fx_rate)
            except ValueError as exc:
                order.status = OrderStatus.REJECTED
                order.rejection_reason = str(exc)
            updated.append(order)

    if updated:
        await db.commit()
        for o in updated:
            await db.refresh(o)

    return [OrderResponse.model_validate(o) for o in updated]


async def cancel_pending_order(
    db: AsyncSession, account: TradingAccount, order_id: str
) -> OrderResponse:
    """Cancel a PENDING order belonging strictly to the active account."""
    res = await db.execute(
        select(Order).where(Order.id == order_id, Order.account_id == account.id)
    )
    order = res.scalar_one_or_none()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found on this trading account.",
        )
    if order.status != OrderStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel order in status {order.status.value}.",
        )
    order.status = OrderStatus.CANCELLED
    await db.commit()
    await db.refresh(order)
    return OrderResponse.model_validate(order)


async def list_account_orders(
    db: AsyncSession, account: TradingAccount
) -> List[OrderResponse]:
    res = await db.execute(
        select(Order)
        .where(Order.account_id == account.id)
        .order_by(Order.created_at.desc())
    )
    return [OrderResponse.model_validate(o) for o in res.scalars().all()]


async def list_account_trades(
    db: AsyncSession, account: TradingAccount
) -> List[TradeFillResponse]:
    res = await db.execute(
        select(Trade, Order)
        .join(Order, Trade.order_id == Order.id)
        .where(Trade.account_id == account.id)
        .order_by(Trade.executed_at.desc())
    )
    rows = res.all()
    return [
        TradeFillResponse(
            id=trade.id,
            order_id=trade.order_id,
            account_id=trade.account_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            executed_price=trade.executed_price,
            executed_qty=trade.executed_qty,
            fees=trade.fees,
            executed_at=trade.executed_at,
        )
        for trade, order in rows
    ]


async def get_portfolio_summary(
    db: AsyncSession, account: TradingAccount
) -> PortfolioSummaryResponse:
    """Compute live portfolio holdings, unrealized/realized P&L, and equity."""
    pos_res = await db.execute(
        select(Position).where(Position.account_id == account.id)
    )
    all_positions = list(pos_res.scalars().all())
    open_positions = [p for p in all_positions if p.quantity > Decimal("0")]

    pending_res = await db.execute(
        select(func.count(Order.id)).where(
            Order.account_id == account.id, Order.status == OrderStatus.PENDING
        )
    )
    pending_count = int(pending_res.scalar() or 0)

    async def value_position(pos: Position) -> PortfolioPositionResponse:
        native_currency = infer_currency(pos.exchange, pos.symbol)
        try:
            quote = await market_data_provider.get_quote(pos.symbol, pos.exchange)
            fx_float = await market_data_provider.get_fx_rate(
                quote.currency, account.currency
            )
            current_price = Decimal(str(quote.last_price)).quantize(Decimal("0.0001"))
            fx_rate = Decimal(str(fx_float)).quantize(Decimal("0.0001"))
            market_val = (pos.quantity * current_price * fx_rate).quantize(
                Decimal("0.0001")
            )
            cost_val = (pos.quantity * pos.avg_entry_price * fx_rate).quantize(
                Decimal("0.0001")
            )
            unrealized = (market_val - cost_val).quantize(Decimal("0.0001"))
            unrealized_pct = (
                ((current_price - pos.avg_entry_price) / pos.avg_entry_price)
                * Decimal("100")
            ).quantize(Decimal("0.01"))
            source_label = f"{quote.source} ({quote.feed_type})"
        except Exception:
            current_price = None
            fx_rate = Decimal("1.0000")
            market_val = None
            unrealized = None
            unrealized_pct = None
            source_label = "Unavailable"

        return PortfolioPositionResponse(
            symbol=pos.symbol,
            exchange=pos.exchange,
            currency=native_currency,
            quantity=pos.quantity,
            avg_entry_price=pos.avg_entry_price,
            current_price=current_price,
            fx_rate_to_account=fx_rate,
            market_value_account=market_val,
            unrealized_pnl_account=unrealized,
            unrealized_pnl_pct=unrealized_pct,
            realized_pnl_account=pos.realized_pnl,
            quote_source=source_label,
        )

    valued_positions = (
        await asyncio.gather(*(value_position(p) for p in open_positions))
        if open_positions
        else []
    )

    holdings_market_value = sum(
        (p.market_value_account or Decimal("0.0000") for p in valued_positions),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))

    total_unrealized = sum(
        (p.unrealized_pnl_account or Decimal("0.0000") for p in valued_positions),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))

    total_realized = sum(
        (p.realized_pnl for p in all_positions),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))

    total_equity = (account.cash_balance + holdings_market_value).quantize(
        Decimal("0.0001")
    )

    return PortfolioSummaryResponse(
        account_id=account.id,
        account_type=account.account_type,
        currency=account.currency,
        cash_balance=account.cash_balance,
        holdings_market_value=holdings_market_value,
        total_equity=total_equity,
        total_unrealized_pnl=total_unrealized,
        total_realized_pnl=total_realized,
        open_positions_count=len(valued_positions),
        pending_orders_count=pending_count,
        positions=list(valued_positions),
    )


async def reset_demo_account(
    db: AsyncSession, account: TradingAccount
) -> TradingAccount:
    """Reset a DEMO account back to ₹10,00,000 virtual cash and clear positions."""
    _enforce_demo_account(account)

    # Cancel any pending orders and clear positions
    res = await db.execute(
        select(Order).where(
            Order.account_id == account.id, Order.status == OrderStatus.PENDING
        )
    )
    for order in res.scalars().all():
        order.status = OrderStatus.CANCELLED

    await db.execute(delete(Position).where(Position.account_id == account.id))

    delta = (INITIAL_DEMO_CASH - account.cash_balance).quantize(Decimal("0.0001"))
    account.cash_balance = INITIAL_DEMO_CASH
    db.add(
        LedgerTransaction(
            account_id=account.id,
            entry_type="DEMO_RESET",
            amount=delta,
            balance_after=INITIAL_DEMO_CASH,
            description="Reset virtual paper trading account to ₹10,00,000",
        )
    )
    await db.commit()
    await db.refresh(account)
    return account
