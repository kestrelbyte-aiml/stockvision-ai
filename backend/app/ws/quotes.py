"""WebSocket fan-out stream for verified quote updates."""

import asyncio
from typing import Optional

import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.core.security import decode_access_token
from app.db.models import ExchangeCode
from app.services.market_data.provider import (
    MarketDataUnavailableError,
    market_data_provider,
)

router = APIRouter(tags=["WebSockets"])


@router.websocket("/ws/quotes")
async def quote_stream(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
) -> None:
    """Stream verified quote updates for the client's subscribed symbol."""
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        payload = decode_access_token(token)
        if not payload.get("sub"):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    except jwt.PyJWTError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    subscription: dict[str, Optional[tuple[str, ExchangeCode]]] = {"target": None}
    stop_event = asyncio.Event()

    async def push_quote_once(symbol: str, exchange: ExchangeCode) -> None:
        try:
            quote = await market_data_provider.get_quote(symbol=symbol, exchange=exchange)
            await websocket.send_json(
                {
                    "type": "quote",
                    "data": quote.model_dump(mode="json"),
                }
            )
        except MarketDataUnavailableError as exc:
            await websocket.send_json(
                {
                    "type": "feed_unavailable",
                    "symbol": symbol,
                    "exchange": exchange.value,
                    "detail": str(exc),
                }
            )

    async def publisher_loop() -> None:
        while not stop_event.is_set():
            target = subscription["target"]
            sleep_sec = 2.0
            if target is not None:
                if target[1] in (ExchangeCode.CRYPTO, ExchangeCode.FOREX):
                    sleep_sec = 1.0
                try:
                    await push_quote_once(target[0], target[1])
                except Exception:
                    break
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=sleep_sec)
            except asyncio.TimeoutError:
                continue

    publisher_task = asyncio.create_task(publisher_loop())

    try:
        while True:
            message = await websocket.receive_json()
            action = str(message.get("action", "")).lower()
            if action == "subscribe":
                raw_symbol = str(message.get("symbol", "")).strip().upper()
                raw_exchange = str(message.get("exchange", "NSE")).strip().upper()
                if not raw_symbol:
                    continue
                try:
                    exchange = ExchangeCode(raw_exchange)
                except ValueError:
                    await websocket.send_json(
                        {"type": "error", "detail": f"Unsupported exchange: {raw_exchange}"}
                    )
                    continue
                subscription["target"] = (raw_symbol, exchange)
                await push_quote_once(raw_symbol, exchange)
            elif action == "unsubscribe":
                subscription["target"] = None
            elif action == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        stop_event.set()
        publisher_task.cancel()
