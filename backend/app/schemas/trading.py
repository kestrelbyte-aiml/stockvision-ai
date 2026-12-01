"""Pydantic schemas for paper/demo trading, portfolio valuation, and risk rules."""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import (
    AccountType,
    ExchangeCode,
    OrderSide,
    OrderStatus,
    OrderType,
)


class PlaceOrderRequest(BaseModel):
    """Order submission ticket."""

    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode = ExchangeCode.NSE
    side: OrderSide
    order_type: OrderType = OrderType.MARKET
    quantity: Decimal = Field(..., gt=Decimal("0"))
    limit_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    stop_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))


class OrderResponse(BaseModel):
    """Persisted order status view."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    account_id: str
    account_type: AccountType
    symbol: str
    exchange: ExchangeCode
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    limit_price: Optional[Decimal] = None
    stop_price: Optional[Decimal] = None
    status: OrderStatus
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class TradeFillResponse(BaseModel):
    """Immutable trade execution fill enriched with order metadata."""

    id: str
    order_id: str
    account_id: str
    symbol: str
    exchange: ExchangeCode
    side: OrderSide
    order_type: OrderType
    executed_price: Decimal
    executed_qty: Decimal
    fees: Decimal
    executed_at: datetime


class OrderExecutionResponse(BaseModel):
    """Result of submitting a trading order."""

    order: OrderResponse
    trade: Optional[TradeFillResponse] = None
    reference_price: Decimal
    quote_source: str
    cash_balance_after: Decimal
    message: str


class PortfolioPositionResponse(BaseModel):
    """Open holding valued against verified market quotes."""

    symbol: str
    exchange: ExchangeCode
    currency: str
    quantity: Decimal
    avg_entry_price: Decimal
    current_price: Optional[Decimal] = None
    fx_rate_to_account: Decimal
    market_value_account: Optional[Decimal] = None
    unrealized_pnl_account: Optional[Decimal] = None
    unrealized_pnl_pct: Optional[Decimal] = None
    realized_pnl_account: Decimal
    quote_source: Optional[str] = None


class PortfolioSummaryResponse(BaseModel):
    """Complete account portfolio and P&L snapshot."""

    account_id: str
    account_type: AccountType
    currency: str
    cash_balance: Decimal
    holdings_market_value: Decimal
    total_equity: Decimal
    total_unrealized_pnl: Decimal
    total_realized_pnl: Decimal
    open_positions_count: int
    pending_orders_count: int
    positions: List[PortfolioPositionResponse]


class RiskRuleResponse(BaseModel):
    """Active risk thresholds for the selected trading account."""

    model_config = ConfigDict(from_attributes=True)

    account_id: str
    max_position_pct: Decimal
    max_daily_loss: Decimal
    max_open_orders: int
    require_stop_loss: bool
    kill_switch_active: bool


class RiskRuleUpdateRequest(BaseModel):
    """Update risk limits or toggle the emergency kill switch."""

    max_position_pct: Optional[Decimal] = Field(default=None, gt=Decimal("0"), le=Decimal("100"))
    max_daily_loss: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    max_open_orders: Optional[int] = Field(default=None, ge=1, le=200)
    require_stop_loss: Optional[bool] = None
    kill_switch_active: Optional[bool] = None
