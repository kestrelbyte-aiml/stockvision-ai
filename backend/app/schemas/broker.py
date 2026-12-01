"""Pydantic schemas for live broker integration and 2-step order confirmation."""

from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.db.models import AccountType, ExchangeCode, OrderSide, OrderStatus, OrderType

BrokerProviderCode = Literal["ZERODHA", "UPSTOX", "ALPACA"]


class BrokerProviderInfo(BaseModel):
    """Metadata describing a supported live broker adapter."""

    provider: BrokerProviderCode
    display_name: str
    supported_exchanges: List[ExchangeCode]
    required_fields: List[str]
    supports_paper_endpoint: bool = False
    description: str


class BrokerConnectRequest(BaseModel):
    """Credentials submitted strictly for verification and Fernet encryption."""

    provider: BrokerProviderCode
    api_key: Optional[str] = Field(default=None, max_length=200)
    api_secret: Optional[str] = Field(default=None, max_length=200)
    access_token: Optional[str] = Field(default=None, max_length=500)
    use_paper_endpoint: bool = False


class BrokerStatusResponse(BaseModel):
    """Credential-free live broker connection status."""

    account_id: str
    account_type: AccountType
    provider: str
    status: str
    cash_balance: Decimal
    currency: str


class LiveOrderPreviewRequest(BaseModel):
    """Step 1 request to validate risk rules and issue a 2-minute confirmation token."""

    symbol: str = Field(..., min_length=1, max_length=30)
    exchange: ExchangeCode
    side: OrderSide
    order_type: OrderType = OrderType.MARKET
    quantity: Decimal = Field(..., gt=Decimal("0"))
    limit_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    stop_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))


class LiveOrderPreviewResponse(BaseModel):
    """Signed preview returned prior to executing a real broker order."""

    confirmation_token: str
    expires_in_seconds: int
    symbol: str
    exchange: ExchangeCode
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    reference_price: Decimal
    estimated_notional: Decimal
    currency: str
    broker_provider: str
    risk_checks_passed: bool
    warning: str


class LiveOrderExecuteRequest(BaseModel):
    """Step 2 explicit confirmation to route the verified order to the broker."""

    confirmation_token: str = Field(..., min_length=10)
    confirm_real_capital: bool


class LiveOrderExecutionResponse(BaseModel):
    """Broker acknowledgement after real order submission."""

    order_id: str
    broker_order_id: str
    broker_provider: str
    status: OrderStatus
    symbol: str
    exchange: ExchangeCode
    side: OrderSide
    quantity: Decimal
    message: str
