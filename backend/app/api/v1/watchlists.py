"""Watchlist CRUD and live quote enrichment endpoints."""

from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db_session
from app.schemas.watchlists import (
    WatchlistAddItemRequest,
    WatchlistCreateRequest,
    WatchlistResponse,
)
from app.services.watchlist_service import (
    add_watchlist_item,
    create_watchlist,
    list_user_watchlists,
    remove_watchlist_item,
)

router = APIRouter(prefix="/watchlists", tags=["Watchlists"])


@router.get("", response_model=List[WatchlistResponse])
async def get_watchlists(
    include_quotes: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[WatchlistResponse]:
    """Return user watchlists, optionally enriched with verified market quotes."""
    return await list_user_watchlists(db, current_user, include_quotes=include_quotes)


@router.post("", response_model=WatchlistResponse, status_code=status.HTTP_201_CREATED)
async def create_user_watchlist(
    payload: WatchlistCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WatchlistResponse:
    """Create a new named watchlist for the authenticated user."""
    return await create_watchlist(db, current_user, payload.name)


@router.post("/{watchlist_id}/items", response_model=WatchlistResponse)
async def add_item(
    watchlist_id: str,
    payload: WatchlistAddItemRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WatchlistResponse:
    """Add an Indian or International symbol to a user-owned watchlist."""
    return await add_watchlist_item(
        db, current_user, watchlist_id, payload.symbol, payload.exchange
    )


@router.delete("/{watchlist_id}/items/{item_id}", response_model=WatchlistResponse)
async def delete_item(
    watchlist_id: str,
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WatchlistResponse:
    """Remove an item from a user-owned watchlist."""
    return await remove_watchlist_item(db, current_user, watchlist_id, item_id)
