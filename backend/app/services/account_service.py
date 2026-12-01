"""Account querying, active-mode selection, and ledger audit services."""

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import LedgerTransaction, TradingAccount, User
from app.schemas.accounts import (
    BrokerConnectionSummary,
    RiskRuleSummary,
    TradingAccountResponse,
)


def serialize_account(
    account: TradingAccount, active_account_id: Optional[str]
) -> TradingAccountResponse:
    """Serialize a TradingAccount ORM entity into a safe API response."""
    return TradingAccountResponse(
        id=account.id,
        user_id=account.user_id,
        account_type=account.account_type,
        label=account.label,
        broker_name=account.broker_name,
        cash_balance=account.cash_balance,
        currency=account.currency,
        is_active=account.is_active,
        is_selected=(account.id == active_account_id),
        broker_connection=(
            BrokerConnectionSummary.model_validate(account.broker_connection)
            if account.broker_connection
            else None
        ),
        risk_rule=(
            RiskRuleSummary.model_validate(account.risk_rule)
            if account.risk_rule
            else None
        ),
        created_at=account.created_at,
    )


async def list_user_accounts(
    db: AsyncSession, user: User
) -> List[TradingAccount]:
    """Return all trading accounts belonging strictly to the given user."""
    stmt = (
        select(TradingAccount)
        .where(TradingAccount.user_id == user.id)
        .options(
            selectinload(TradingAccount.broker_connection),
            selectinload(TradingAccount.risk_rule),
        )
        .order_by(TradingAccount.account_type.asc(), TradingAccount.created_at.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_user_account_by_id(
    db: AsyncSession, user_id: str, account_id: str
) -> TradingAccount:
    """Fetch an account while enforcing strict user ownership."""
    stmt = (
        select(TradingAccount)
        .where(TradingAccount.id == account_id, TradingAccount.user_id == user_id)
        .options(
            selectinload(TradingAccount.broker_connection),
            selectinload(TradingAccount.risk_rule),
        )
    )
    result = await db.execute(stmt)
    account = result.scalar_one_or_none()
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trading account not found for this user.",
        )
    return account


async def select_active_account(
    db: AsyncSession, user: User, account_id: str
) -> TradingAccount:
    """Switch the user's active execution context between isolated accounts."""
    account = await get_user_account_by_id(db, user.id, account_id)
    if not account.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot activate a disabled trading account.",
        )

    user.active_account_id = account.id
    await db.commit()
    await db.refresh(user)
    return account


async def get_account_ledger(
    db: AsyncSession, user_id: str, account_id: str
) -> List[LedgerTransaction]:
    """Return immutable cash ledger transactions for a user-owned account."""
    await get_user_account_by_id(db, user_id, account_id)
    stmt = (
        select(LedgerTransaction)
        .where(LedgerTransaction.account_id == account_id)
        .order_by(LedgerTransaction.created_at.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())
