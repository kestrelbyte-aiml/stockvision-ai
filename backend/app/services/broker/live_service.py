"""Live broker connection vault, balance sync, and 2-step confirmed execution."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import decrypt_credentials, encrypt_credentials
from app.db.models import (
    AccountType,
    BrokerConnection,
    ExchangeCode,
    LedgerTransaction,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    TradingAccount,
    User,
)
from app.schemas.broker import (
    BrokerConnectRequest,
    BrokerStatusResponse,
    LiveOrderExecuteRequest,
    LiveOrderExecutionResponse,
    LiveOrderPreviewRequest,
    LiveOrderPreviewResponse,
)
from app.schemas.trading import PlaceOrderRequest
from app.services.broker.adapters import BROKER_ADAPTERS, BrokerAdapterError
from app.services.market_data.provider import (
    MarketDataUnavailableError,
    market_data_provider,
)
from app.services.trading.risk_service import validate_pre_trade_risk

LIVE_CONFIRM_TTL_SECONDS = 120


def _require_live_account(account: TradingAccount) -> None:
    if account.account_type != AccountType.LIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Live broker operations are strictly isolated to LIVE accounts. "
                "Switch to your LIVE account first."
            ),
        )


def _clean_symbol(symbol: str) -> str:
    return symbol.strip().upper().removesuffix(".NS").removesuffix(".BO")


async def _get_broker_connection(
    db: AsyncSession, account: TradingAccount
) -> BrokerConnection:
    res = await db.execute(
        select(BrokerConnection).where(BrokerConnection.account_id == account.id)
    )
    conn = res.scalar_one_or_none()
    if conn is None:
        conn = BrokerConnection(
            account_id=account.id,
            broker_provider="UNLINKED",
            status="DISCONNECTED",
        )
        db.add(conn)
        await db.flush()
    return conn


async def get_broker_status(
    db: AsyncSession, account: TradingAccount
) -> BrokerStatusResponse:
    """Return safe, credential-free broker connection status."""
    _require_live_account(account)
    conn = await _get_broker_connection(db, account)
    return BrokerStatusResponse(
        account_id=account.id,
        account_type=account.account_type,
        provider=conn.broker_provider,
        status=conn.status,
        cash_balance=account.cash_balance,
        currency=account.currency,
    )


async def connect_live_broker(
    db: AsyncSession, account: TradingAccount, payload: BrokerConnectRequest
) -> BrokerStatusResponse:
    """Validate credentials against broker REST API, encrypt at rest, and sync cash."""
    _require_live_account(account)
    adapter = BROKER_ADAPTERS[payload.provider]
    cred_dict = {
        "api_key": payload.api_key or "",
        "api_secret": payload.api_secret or "",
        "access_token": payload.access_token or "",
        "use_paper_endpoint": payload.use_paper_endpoint,
    }

    try:
        cash, currency = await adapter.validate_and_get_balance(cred_dict)
    except BrokerAdapterError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    conn = await _get_broker_connection(db, account)
    conn.broker_provider = payload.provider
    conn.encrypted_access_token = encrypt_credentials(cred_dict)
    conn.status = "CONNECTED"

    account.broker_name = payload.provider
    account.cash_balance = cash
    account.currency = currency

    db.add(
        LedgerTransaction(
            account_id=account.id,
            entry_type="BROKER_SYNC",
            amount=cash,
            balance_after=cash,
            description=f"Connected {payload.provider} and synced live balance ({cash} {currency})",
        )
    )
    await db.commit()
    await db.refresh(account)
    await db.refresh(conn)

    return BrokerStatusResponse(
        account_id=account.id,
        account_type=account.account_type,
        provider=conn.broker_provider,
        status=conn.status,
        cash_balance=account.cash_balance,
        currency=account.currency,
    )


async def sync_live_broker(
    db: AsyncSession, account: TradingAccount
) -> BrokerStatusResponse:
    """Re-sync cash balance from the connected external broker."""
    _require_live_account(account)
    conn = await _get_broker_connection(db, account)
    if conn.status != "CONNECTED" or not conn.encrypted_access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No live broker is currently connected.",
        )

    adapter = BROKER_ADAPTERS.get(conn.broker_provider)  # type: ignore[arg-type]
    if adapter is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported broker provider: {conn.broker_provider}",
        )

    creds = decrypt_credentials(conn.encrypted_access_token)
    try:
        cash, currency = await adapter.validate_and_get_balance(creds)
    except BrokerAdapterError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    account.cash_balance = cash
    account.currency = currency
    await db.commit()
    await db.refresh(account)

    return BrokerStatusResponse(
        account_id=account.id,
        account_type=account.account_type,
        provider=conn.broker_provider,
        status=conn.status,
        cash_balance=account.cash_balance,
        currency=account.currency,
    )


async def disconnect_live_broker(
    db: AsyncSession, account: TradingAccount
) -> BrokerStatusResponse:
    """Revoke and wipe encrypted broker credentials from the LIVE account."""
    _require_live_account(account)
    conn = await _get_broker_connection(db, account)
    conn.broker_provider = "UNLINKED"
    conn.encrypted_access_token = None
    conn.token_expires_at = None
    conn.status = "DISCONNECTED"

    account.broker_name = "UNLINKED"
    account.cash_balance = Decimal("0.0000")
    await db.commit()
    await db.refresh(account)

    return BrokerStatusResponse(
        account_id=account.id,
        account_type=account.account_type,
        provider=conn.broker_provider,
        status=conn.status,
        cash_balance=account.cash_balance,
        currency=account.currency,
    )


async def preview_live_order(
    db: AsyncSession,
    user: User,
    account: TradingAccount,
    payload: LiveOrderPreviewRequest,
) -> LiveOrderPreviewResponse:
    """Step 1: Verify broker session, market price, and risk limits; issue preview token."""
    _require_live_account(account)
    conn = await _get_broker_connection(db, account)
    if conn.status != "CONNECTED" or not conn.encrypted_access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connect a live broker before previewing a real order.",
        )

    adapter = BROKER_ADAPTERS.get(conn.broker_provider)  # type: ignore[arg-type]
    if adapter is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connected broker adapter unavailable.",
        )

    try:
        adapter.validate_exchange(payload.exchange)
    except BrokerAdapterError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    clean_sym = _clean_symbol(payload.symbol)
    try:
        quote = await market_data_provider.get_quote(clean_sym, payload.exchange)
        fx_float = await market_data_provider.get_fx_rate(
            quote.currency, account.currency
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    ref_price = Decimal(str(quote.last_price)).quantize(Decimal("0.0001"))
    fx_rate = Decimal(str(fx_float)).quantize(Decimal("0.0001"))
    est_notional = (payload.quantity * ref_price * fx_rate).quantize(Decimal("0.0001"))

    order_req = PlaceOrderRequest(
        symbol=clean_sym,
        exchange=payload.exchange,
        side=payload.side,
        order_type=payload.order_type,
        quantity=payload.quantity,
        limit_price=payload.limit_price,
        stop_price=payload.stop_price,
    )

    await validate_pre_trade_risk(
        db=db,
        account=account,
        payload=order_req,
        clean_symbol=clean_sym,
        reference_price=ref_price,
        fx_rate=fx_rate,
        estimated_fee_acct=Decimal("0.0000"),
        existing_prices_acct={(clean_sym, payload.exchange): ref_price * fx_rate},
    )

    settings = get_settings()
    token_payload = {
        "purpose": "live_order_confirm",
        "sub": user.id,
        "account_id": account.id,
        "broker_provider": conn.broker_provider,
        "symbol": clean_sym,
        "exchange": payload.exchange.value,
        "side": payload.side.value,
        "order_type": payload.order_type.value,
        "quantity": str(payload.quantity),
        "limit_price": str(payload.limit_price) if payload.limit_price is not None else None,
        "stop_price": str(payload.stop_price) if payload.stop_price is not None else None,
        "ref_price": str(ref_price),
        "fx_rate": str(fx_rate),
        "exp": datetime.now(timezone.utc)
        + timedelta(seconds=LIVE_CONFIRM_TTL_SECONDS),
    }
    conf_token = jwt.encode(
        token_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )

    return LiveOrderPreviewResponse(
        confirmation_token=conf_token,
        expires_in_seconds=LIVE_CONFIRM_TTL_SECONDS,
        symbol=clean_sym,
        exchange=payload.exchange,
        side=payload.side,
        order_type=payload.order_type,
        quantity=payload.quantity,
        reference_price=ref_price,
        estimated_notional=est_notional,
        currency=account.currency,
        broker_provider=conn.broker_provider,
        risk_checks_passed=True,
        warning=(
            f"REAL ORDER WARNING: Confirming will submit {payload.side.value} "
            f"{payload.quantity} {clean_sym} ({payload.exchange.value}) directly to {conn.broker_provider}."
        ),
    )


async def execute_live_order(
    db: AsyncSession,
    user: User,
    account: TradingAccount,
    payload: LiveOrderExecuteRequest,
) -> LiveOrderExecutionResponse:
    """Step 2: Verify confirmation token, re-run risk checks, and submit to broker."""
    _require_live_account(account)
    if not payload.confirm_real_capital:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit real-capital confirmation (confirm_real_capital=true) is required.",
        )

    settings = get_settings()
    try:
        claims = jwt.decode(
            payload.confirmation_token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Live order confirmation token is invalid or expired. Please preview again.",
        ) from exc

    if (
        claims.get("purpose") != "live_order_confirm"
        or claims.get("sub") != user.id
        or claims.get("account_id") != account.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Confirmation token does not match current user or LIVE account.",
        )

    conn = await _get_broker_connection(db, account)
    if (
        conn.status != "CONNECTED"
        or not conn.encrypted_access_token
        or conn.broker_provider != claims.get("broker_provider")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connected broker session changed or disconnected.",
        )

    adapter = BROKER_ADAPTERS[conn.broker_provider]  # type: ignore[index]
    clean_sym = str(claims["symbol"])
    exchange = ExchangeCode(claims["exchange"])
    side = OrderSide(claims["side"])
    order_type = OrderType(claims["order_type"])
    qty = Decimal(str(claims["quantity"]))
    limit_p: Optional[Decimal] = (
        Decimal(str(claims["limit_price"])) if claims.get("limit_price") else None
    )
    stop_p: Optional[Decimal] = (
        Decimal(str(claims["stop_price"])) if claims.get("stop_price") else None
    )
    ref_price = Decimal(str(claims["ref_price"]))
    fx_rate = Decimal(str(claims["fx_rate"]))

    order_req = PlaceOrderRequest(
        symbol=clean_sym,
        exchange=exchange,
        side=side,
        order_type=order_type,
        quantity=qty,
        limit_price=limit_p,
        stop_price=stop_p,
    )

    # Re-validate risk limits (including Kill Switch) right before broker dispatch
    await validate_pre_trade_risk(
        db=db,
        account=account,
        payload=order_req,
        clean_symbol=clean_sym,
        reference_price=ref_price,
        fx_rate=fx_rate,
        estimated_fee_acct=Decimal("0.0000"),
        existing_prices_acct={(clean_sym, exchange): ref_price * fx_rate},
    )

    creds = decrypt_credentials(conn.encrypted_access_token)
    try:
        broker_order_id = await adapter.place_order(creds, order_req, clean_sym)
    except BrokerAdapterError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    order = Order(
        account_id=account.id,
        account_type=AccountType.LIVE,
        symbol=clean_sym,
        exchange=exchange,
        side=side,
        order_type=order_type,
        quantity=qty,
        limit_price=limit_p,
        stop_price=stop_p,
        status=OrderStatus.PENDING,
        broker_order_id=broker_order_id,
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)

    return LiveOrderExecutionResponse(
        order_id=order.id,
        broker_order_id=broker_order_id,
        broker_provider=conn.broker_provider,
        status=order.status,
        symbol=clean_sym,
        exchange=exchange,
        side=side,
        quantity=qty,
        message=f"Submitted live order to {conn.broker_provider} (Broker ID: {broker_order_id}).",
    )
