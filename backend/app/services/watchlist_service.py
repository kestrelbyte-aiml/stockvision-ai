"""Persistent user watchlist management with verified live quote enrichment."""

import asyncio
from decimal import Decimal
from typing import List, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import ExchangeCode, Instrument, User, Watchlist, WatchlistItem
from app.schemas.watchlists import WatchlistItemResponse, WatchlistResponse
from app.services.market_data.catalog import lookup_instrument_meta
from app.services.market_data.provider import market_data_provider


async def _get_or_create_instrument(
    db: AsyncSession, symbol: str, exchange: ExchangeCode
) -> Instrument:
    meta = lookup_instrument_meta(symbol, exchange)
    stmt = select(Instrument).where(
        Instrument.symbol == meta.symbol, Instrument.exchange == meta.exchange
    )
    res = await db.execute(stmt)
    existing = res.scalar_one_or_none()
    if existing is not None:
        return existing

    instrument = Instrument(
        symbol=meta.symbol,
        exchange=meta.exchange,
        name=meta.name,
        sector=meta.sector,
        currency=meta.currency,
        lot_size=1,
        tick_size=Decimal("0.0500"),
    )
    db.add(instrument)
    await db.flush()
    return instrument


async def _load_user_watchlists(db: AsyncSession, user_id: str) -> List[Watchlist]:
    stmt = (
        select(Watchlist)
        .where(Watchlist.user_id == user_id)
        .options(selectinload(Watchlist.items))
        .order_by(Watchlist.created_at.asc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def _serialize_watchlist(
    db: AsyncSession, watchlist: Watchlist, include_quotes: bool = False
) -> WatchlistResponse:
    items_sorted = sorted(watchlist.items, key=lambda x: (x.sort_order, x.created_at))
    inst_ids = [item.instrument_id for item in items_sorted]
    instruments_by_id: dict[str, Instrument] = {}
    if inst_ids:
        res = await db.execute(select(Instrument).where(Instrument.id.in_(inst_ids)))
        for inst in res.scalars().all():
            instruments_by_id[inst.id] = inst

    quote_map: dict[Tuple[str, ExchangeCode], tuple] = {}
    if include_quotes and instruments_by_id:
        pairs = list(
            {(inst.symbol, inst.exchange) for inst in instruments_by_id.values()}
        )

        async def fetch_one(sym: str, ex: ExchangeCode):
            try:
                q = await market_data_provider.get_quote(sym, ex)
                return (sym, ex), (q, None)
            except Exception as exc:
                return (sym, ex), (None, str(exc))

        results = await asyncio.gather(*(fetch_one(s, e) for s, e in pairs))
        for key, val in results:
            quote_map[key] = val

    serialized_items: List[WatchlistItemResponse] = []
    for item in items_sorted:
        inst = instruments_by_id.get(item.instrument_id)
        if inst is None:
            continue
        meta = lookup_instrument_meta(inst.symbol, inst.exchange)
        quote_obj, quote_err = quote_map.get(
            (inst.symbol, inst.exchange), (None, None)
        )
        serialized_items.append(
            WatchlistItemResponse(
                id=item.id,
                watchlist_id=watchlist.id,
                instrument_id=inst.id,
                symbol=inst.symbol,
                exchange=inst.exchange,
                provider_symbol=meta.provider_symbol,
                name=inst.name,
                sector=inst.sector,
                currency=inst.currency,
                sort_order=item.sort_order,
                quote=quote_obj,
                quote_error=quote_err,
            )
        )

    return WatchlistResponse(
        id=watchlist.id,
        user_id=watchlist.user_id,
        name=watchlist.name,
        created_at=watchlist.created_at,
        items=serialized_items,
    )


async def list_user_watchlists(
    db: AsyncSession, user: User, include_quotes: bool = False
) -> List[WatchlistResponse]:
    """Return user watchlists, auto-creating a default Core Watchlist if none exist."""
    watchlists = await _load_user_watchlists(db, user.id)
    if not watchlists:
        default_wl = Watchlist(user_id=user.id, name="Core Watchlist")
        db.add(default_wl)
        await db.commit()
        watchlists = await _load_user_watchlists(db, user.id)

    return [
        await _serialize_watchlist(db, wl, include_quotes=include_quotes)
        for wl in watchlists
    ]


async def create_watchlist(
    db: AsyncSession, user: User, name: str
) -> WatchlistResponse:
    """Create a new named watchlist for the authenticated user."""
    cleaned = name.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Watchlist name cannot be empty.",
        )
    wl = Watchlist(user_id=user.id, name=cleaned)
    db.add(wl)
    await db.commit()
    refreshed = await _load_user_watchlists(db, user.id)
    created = next(w for w in refreshed if w.id == wl.id)
    return await _serialize_watchlist(db, created, include_quotes=False)


async def add_watchlist_item(
    db: AsyncSession,
    user: User,
    watchlist_id: str,
    symbol: str,
    exchange: ExchangeCode,
) -> WatchlistResponse:
    """Add an instrument to a user-owned watchlist."""
    stmt = (
        select(Watchlist)
        .where(Watchlist.id == watchlist_id, Watchlist.user_id == user.id)
        .options(selectinload(Watchlist.items))
    )
    res = await db.execute(stmt)
    watchlist = res.scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Watchlist not found.",
        )

    instrument = await _get_or_create_instrument(db, symbol, exchange)
    if any(i.instrument_id == instrument.id for i in watchlist.items):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{instrument.symbol} ({instrument.exchange.value}) is already in this watchlist.",
        )

    next_order = (
        max((i.sort_order for i in watchlist.items), default=-1) + 1
    )
    db.add(
        WatchlistItem(
            watchlist_id=watchlist.id,
            instrument_id=instrument.id,
            sort_order=next_order,
        )
    )
    await db.commit()

    refreshed = await db.execute(
        select(Watchlist)
        .where(Watchlist.id == watchlist.id)
        .options(selectinload(Watchlist.items))
        .execution_options(populate_existing=True)
    )
    return await _serialize_watchlist(db, refreshed.scalar_one(), include_quotes=True)


async def remove_watchlist_item(
    db: AsyncSession, user: User, watchlist_id: str, item_id: str
) -> WatchlistResponse:
    """Remove an item from a user-owned watchlist."""
    stmt = (
        select(Watchlist)
        .where(Watchlist.id == watchlist_id, Watchlist.user_id == user.id)
        .options(selectinload(Watchlist.items))
    )
    res = await db.execute(stmt)
    watchlist = res.scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Watchlist not found.",
        )

    target = next((i for i in watchlist.items if i.id == item_id), None)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Watchlist item not found.",
        )

    await db.delete(target)
    await db.commit()

    refreshed = await db.execute(
        select(Watchlist)
        .where(Watchlist.id == watchlist.id)
        .options(selectinload(Watchlist.items))
        .execution_options(populate_existing=True)
    )
    return await _serialize_watchlist(db, refreshed.scalar_one(), include_quotes=True)
