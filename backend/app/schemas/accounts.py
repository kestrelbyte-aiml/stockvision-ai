"""Pydantic schemas for isolated DEMO and LIVE trading accounts."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.db.models import AccountType


class RiskRuleSummary(BaseModel):
    """Per-account pre-trade risk configuration."""

    model_config = ConfigDict(from_attributes=True)

    max_position_pct: Decimal
    max_daily_loss: Decimal
    max_open_orders: int
    require_stop_loss: bool
    kill_switch_active: bool


class BrokerConnectionSummary(BaseModel):
    """Safe, credential-free broker status metadata."""

    model_config = ConfigDict(from_attributes=True)

    broker_provider: str
    status: str
    token_expires_at: Optional[datetime] = None


class TradingAccountResponse(BaseModel):
    """Isolated trading account view with explicit DEMO vs LIVE distinction."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    account_type: AccountType
    label: str
    broker_name: str
    cash_balance: Decimal
    currency: str
    is_active: bool
    is_selected: bool = False
    broker_connection: Optional[BrokerConnectionSummary] = None
    risk_rule: Optional[RiskRuleSummary] = None
    created_at: datetime


class LedgerTransactionResponse(BaseModel):
    """Immutable cash ledger entry for an isolated trading account."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    account_id: str
    entry_type: str
    amount: Decimal
    balance_after: Decimal
    reference_id: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime


class AccountSwitchResponse(BaseModel):
    """Confirmation payload after switching between DEMO and LIVE accounts."""

    message: str
    active_account: TradingAccountResponse
