"""Authentication and isolated Demo/Live account provisioning service."""

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.db.models import (
    AccountType,
    BrokerConnection,
    LedgerTransaction,
    RiskRule,
    TradingAccount,
    User,
)
from app.schemas.auth import RegisterRequest

INITIAL_DEMO_CAPITAL_INR = Decimal("1000000.0000")


async def register_user(db: AsyncSession, payload: RegisterRequest) -> User:
    """Register a user and atomically provision isolated DEMO and LIVE accounts."""
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        preferred_currency=payload.preferred_currency,
    )
    db.add(user)
    await db.flush()

    # 1. Isolated Paper/Demo Account initialized with ₹10,00,000 virtual capital
    demo_account = TradingAccount(
        user_id=user.id,
        account_type=AccountType.DEMO,
        label="Virtual Paper Account",
        broker_name="PAPER",
        cash_balance=INITIAL_DEMO_CAPITAL_INR,
        currency="INR",
        is_active=True,
    )
    db.add(demo_account)
    await db.flush()

    db.add(
        LedgerTransaction(
            account_id=demo_account.id,
            entry_type="INITIAL_VIRTUAL_CREDIT",
            amount=INITIAL_DEMO_CAPITAL_INR,
            balance_after=INITIAL_DEMO_CAPITAL_INR,
            description="Initial ₹10,00,000 virtual paper trading capital",
        )
    )
    db.add(
        RiskRule(
            account_id=demo_account.id,
            max_position_pct=Decimal("25.00"),
            max_daily_loss=Decimal("50000.0000"),
            max_open_orders=20,
            require_stop_loss=False,
            kill_switch_active=False,
        )
    )

    # 2. Isolated Live Broker Account slot (zero balance, disconnected until Phase 7)
    live_account = TradingAccount(
        user_id=user.id,
        account_type=AccountType.LIVE,
        label="Live Broker Account",
        broker_name="UNLINKED",
        cash_balance=Decimal("0.0000"),
        currency=payload.preferred_currency,
        is_active=True,
    )
    db.add(live_account)
    await db.flush()

    db.add(
        BrokerConnection(
            account_id=live_account.id,
            broker_provider="UNLINKED",
            status="DISCONNECTED",
        )
    )
    db.add(
        RiskRule(
            account_id=live_account.id,
            max_position_pct=Decimal("15.00"),
            max_daily_loss=Decimal("25000.0000"),
            max_open_orders=10,
            require_stop_loss=True,
            kill_switch_active=False,
        )
    )

    # Default the user's active context safely to DEMO
    user.active_account_id = demo_account.id
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User:
    """Validate user credentials and return the active User entity."""
    result = await db.execute(select(User).where(User.email == email.strip().lower()))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )
    return user
