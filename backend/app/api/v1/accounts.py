"""Isolated trading account inspection, mode switching, and ledger audit routes."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_active_account, get_current_user
from app.db.models import TradingAccount, User
from app.db.session import get_db_session
from app.schemas.accounts import (
    AccountSwitchResponse,
    LedgerTransactionResponse,
    TradingAccountResponse,
)
from app.services.account_service import (
    get_account_ledger,
    list_user_accounts,
    select_active_account,
    serialize_account,
)

router = APIRouter(prefix="/accounts", tags=["Accounts & Isolation"])


@router.get("", response_model=List[TradingAccountResponse])
async def get_accounts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[TradingAccountResponse]:
    """List all DEMO and LIVE accounts owned by the authenticated user."""
    accounts = await list_user_accounts(db, current_user)
    return [serialize_account(acc, current_user.active_account_id) for acc in accounts]


@router.get("/active", response_model=TradingAccountResponse)
async def get_current_active_account(
    active_account: TradingAccount = Depends(get_active_account),
    current_user: User = Depends(get_current_user),
) -> TradingAccountResponse:
    """Return the currently active execution account (DEMO or LIVE)."""
    return serialize_account(active_account, current_user.active_account_id)


@router.post("/{account_id}/select", response_model=AccountSwitchResponse)
async def switch_active_account(
    account_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> AccountSwitchResponse:
    """Persistently switch active execution context between DEMO and LIVE."""
    account = await select_active_account(db, current_user, account_id)
    return AccountSwitchResponse(
        message=f"Switched active account context to {account.account_type.value} ({account.label}).",
        active_account=serialize_account(account, current_user.active_account_id),
    )


@router.get("/{account_id}/ledger", response_model=List[LedgerTransactionResponse])
async def read_account_ledger(
    account_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[LedgerTransactionResponse]:
    """Return the immutable cash ledger for a user-owned account."""
    entries = await get_account_ledger(db, current_user.id, account_id)
    return [LedgerTransactionResponse.model_validate(entry) for entry in entries]
