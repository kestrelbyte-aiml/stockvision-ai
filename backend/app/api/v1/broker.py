"""Live broker connection, balance sync, and 2-step order execution routes."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_active_account, get_current_user
from app.db.models import TradingAccount, User
from app.db.session import get_db_session
from app.schemas.broker import (
    BrokerConnectRequest,
    BrokerProviderInfo,
    BrokerStatusResponse,
    LiveOrderExecuteRequest,
    LiveOrderExecutionResponse,
    LiveOrderPreviewRequest,
    LiveOrderPreviewResponse,
)
from app.services.broker.adapters import BROKER_PROVIDER_CATALOG
from app.services.broker.live_service import (
    connect_live_broker,
    disconnect_live_broker,
    execute_live_order,
    get_broker_status,
    preview_live_order,
    sync_live_broker,
)

router = APIRouter(prefix="/broker", tags=["Live Broker Gateway"])


@router.get("/providers", response_model=List[BrokerProviderInfo])
async def list_broker_providers(
    _current_user: User = Depends(get_current_user),
) -> List[BrokerProviderInfo]:
    """List supported Indian and International broker adapters."""
    return BROKER_PROVIDER_CATALOG


@router.get("/status", response_model=BrokerStatusResponse)
async def read_broker_status(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> BrokerStatusResponse:
    """Read live broker connection state for the active LIVE account."""
    return await get_broker_status(db, active_account)


@router.post("/connect", response_model=BrokerStatusResponse)
async def connect_broker(
    payload: BrokerConnectRequest,
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> BrokerStatusResponse:
    """Verify broker API credentials, encrypt at rest, and sync live balance."""
    return await connect_live_broker(db, active_account, payload)


@router.post("/sync", response_model=BrokerStatusResponse)
async def sync_broker(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> BrokerStatusResponse:
    """Refresh live account cash balance from the connected broker."""
    return await sync_live_broker(db, active_account)


@router.delete("/connection", response_model=BrokerStatusResponse)
async def disconnect_broker(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> BrokerStatusResponse:
    """Disconnect live broker and wipe stored encrypted credentials."""
    return await disconnect_live_broker(db, active_account)


@router.post("/orders/preview", response_model=LiveOrderPreviewResponse)
async def preview_order(
    payload: LiveOrderPreviewRequest,
    current_user: User = Depends(get_current_user),
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> LiveOrderPreviewResponse:
    """Step 1: Verify risk guardrails and issue a signed confirmation token."""
    return await preview_live_order(db, current_user, active_account, payload)


@router.post("/orders/execute", response_model=LiveOrderExecutionResponse)
async def execute_order(
    payload: LiveOrderExecuteRequest,
    current_user: User = Depends(get_current_user),
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> LiveOrderExecutionResponse:
    """Step 2: Validate confirmation token and dispatch order to live broker."""
    return await execute_live_order(db, current_user, active_account, payload)
