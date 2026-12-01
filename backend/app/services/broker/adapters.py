"""Official REST broker adapters for Zerodha Kite, Upstox, and Alpaca."""

import ssl
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict, List, Tuple

import httpx
import truststore

from app.db.models import ExchangeCode, OrderSide, OrderType
from app.schemas.broker import BrokerProviderCode, BrokerProviderInfo
from app.schemas.trading import PlaceOrderRequest

_SSL_CTX = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


class BrokerAdapterError(Exception):
    """Raised when broker authentication fails or an order is rejected."""


class BaseBrokerAdapter(ABC):
    """Unified contract for live equity execution brokers."""

    provider_code: BrokerProviderCode
    supported_exchanges: List[ExchangeCode]

    def validate_exchange(self, exchange: ExchangeCode) -> None:
        if exchange not in self.supported_exchanges:
            supported = ", ".join(e.value for e in self.supported_exchanges)
            raise BrokerAdapterError(
                f"{self.provider_code} supports [{supported}], not {exchange.value}."
            )

    @abstractmethod
    async def validate_and_get_balance(
        self, credentials: dict
    ) -> Tuple[Decimal, str]:
        """Verify credentials against the broker REST API and return (cash, currency)."""

    @abstractmethod
    async def place_order(
        self, credentials: dict, order: PlaceOrderRequest, clean_symbol: str
    ) -> str:
        """Submit a real order to the broker and return the broker order ID."""


class AlpacaAdapter(BaseBrokerAdapter):
    """Alpaca Trading API v2 adapter for US NASDAQ/NYSE equities."""

    provider_code = "ALPACA"
    supported_exchanges = [ExchangeCode.NASDAQ, ExchangeCode.NYSE]

    @staticmethod
    def _base_url(credentials: dict) -> str:
        return (
            "https://paper-api.alpaca.markets"
            if credentials.get("use_paper_endpoint")
            else "https://api.alpaca.markets"
        )

    @staticmethod
    def _headers(credentials: dict) -> dict[str, str]:
        api_key = (credentials.get("api_key") or "").strip()
        api_secret = (credentials.get("api_secret") or "").strip()
        if not api_key or not api_secret:
            raise BrokerAdapterError(
                "Alpaca requires both api_key and api_secret."
            )
        return {
            "APCA-API-KEY-ID": api_key,
            "APCA-API-SECRET-KEY": api_secret,
            "Accept": "application/json",
        }

    async def validate_and_get_balance(
        self, credentials: dict
    ) -> Tuple[Decimal, str]:
        url = f"{self._base_url(credentials)}/v2/account"
        try:
            async with httpx.AsyncClient(
                verify=_SSL_CTX, headers=self._headers(credentials), timeout=10.0
            ) as client:
                res = await client.get(url)
        except Exception as exc:
            raise BrokerAdapterError(f"Unable to reach Alpaca API: {exc}") from exc

        if res.status_code != 200:
            raise BrokerAdapterError(
                f"Alpaca authentication failed (HTTP {res.status_code})."
            )
        data = res.json()
        cash = Decimal(str(data.get("cash", "0"))).quantize(Decimal("0.0001"))
        currency = str(data.get("currency", "USD")).upper()
        return cash, currency

    async def place_order(
        self, credentials: dict, order: PlaceOrderRequest, clean_symbol: str
    ) -> str:
        self.validate_exchange(order.exchange)
        type_map = {
            OrderType.MARKET: "market",
            OrderType.LIMIT: "limit",
            OrderType.STOP_LOSS: "stop",
        }
        payload: dict = {
            "symbol": clean_symbol,
            "qty": str(order.quantity),
            "side": "buy" if order.side == OrderSide.BUY else "sell",
            "type": type_map[order.order_type],
            "time_in_force": "day",
        }
        if order.limit_price is not None and order.order_type == OrderType.LIMIT:
            payload["limit_price"] = str(order.limit_price)
        if order.stop_price is not None and order.order_type == OrderType.STOP_LOSS:
            payload["stop_price"] = str(order.stop_price)

        url = f"{self._base_url(credentials)}/v2/orders"
        try:
            async with httpx.AsyncClient(
                verify=_SSL_CTX, headers=self._headers(credentials), timeout=10.0
            ) as client:
                res = await client.post(url, json=payload)
        except Exception as exc:
            raise BrokerAdapterError(f"Alpaca order submission failed: {exc}") from exc

        if res.status_code not in (200, 201):
            raise BrokerAdapterError(
                f"Alpaca rejected order (HTTP {res.status_code}): {res.text}"
            )
        return str(res.json().get("id", ""))


class ZerodhaKiteAdapter(BaseBrokerAdapter):
    """Zerodha Kite Connect v3 adapter for Indian NSE/BSE equities."""

    provider_code = "ZERODHA"
    supported_exchanges = [ExchangeCode.NSE, ExchangeCode.BSE]
    base_url = "https://api.kite.trade"

    @staticmethod
    def _headers(credentials: dict) -> dict[str, str]:
        api_key = (credentials.get("api_key") or "").strip()
        access_token = (credentials.get("access_token") or "").strip()
        if not api_key or not access_token:
            raise BrokerAdapterError(
                "Zerodha Kite requires both api_key and access_token."
            )
        return {
            "X-Kite-Version": "3",
            "Authorization": f"token {api_key}:{access_token}",
        }

    async def validate_and_get_balance(
        self, credentials: dict
    ) -> Tuple[Decimal, str]:
        url = f"{self.base_url}/user/margins/equity"
        try:
            async with httpx.AsyncClient(
                verify=_SSL_CTX, headers=self._headers(credentials), timeout=10.0
            ) as client:
                res = await client.get(url)
        except Exception as exc:
            raise BrokerAdapterError(f"Unable to reach Zerodha Kite API: {exc}") from exc

        if res.status_code != 200:
            raise BrokerAdapterError(
                f"Zerodha Kite authentication failed (HTTP {res.status_code})."
            )
        data = (res.json().get("data") or {}).get("available") or {}
        cash = Decimal(str(data.get("cash", "0"))).quantize(Decimal("0.0001"))
        return cash, "INR"

    async def place_order(
        self, credentials: dict, order: PlaceOrderRequest, clean_symbol: str
    ) -> str:
        self.validate_exchange(order.exchange)
        type_map = {
            OrderType.MARKET: "MARKET",
            OrderType.LIMIT: "LIMIT",
            OrderType.STOP_LOSS: "SL-M",
        }
        form = {
            "tradingsymbol": clean_symbol,
            "exchange": order.exchange.value,
            "transaction_type": order.side.value,
            "order_type": type_map[order.order_type],
            "quantity": int(order.quantity),
            "product": "CNC",
            "validity": "DAY",
        }
        if order.limit_price is not None and order.order_type == OrderType.LIMIT:
            form["price"] = float(order.limit_price)
        if order.stop_price is not None and order.order_type == OrderType.STOP_LOSS:
            form["trigger_price"] = float(order.stop_price)

        url = f"{self.base_url}/orders/regular"
        try:
            async with httpx.AsyncClient(
                verify=_SSL_CTX, headers=self._headers(credentials), timeout=10.0
            ) as client:
                res = await client.post(url, data=form)
        except Exception as exc:
            raise BrokerAdapterError(f"Zerodha order submission failed: {exc}") from exc

        if res.status_code != 200:
            raise BrokerAdapterError(
                f"Zerodha rejected order (HTTP {res.status_code}): {res.text}"
            )
        return str((res.json().get("data") or {}).get("order_id", ""))


class UpstoxAdapter(BaseBrokerAdapter):
    """Upstox v2 API adapter for Indian NSE/BSE equities."""

    provider_code = "UPSTOX"
    supported_exchanges = [ExchangeCode.NSE, ExchangeCode.BSE]
    base_url = "https://api.upstox.com/v2"

    @staticmethod
    def _headers(credentials: dict) -> dict[str, str]:
        access_token = (credentials.get("access_token") or "").strip()
        if not access_token:
            raise BrokerAdapterError("Upstox requires an OAuth access_token.")
        return {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        }

    async def validate_and_get_balance(
        self, credentials: dict
    ) -> Tuple[Decimal, str]:
        url = f"{self.base_url}/user/get-funds-and-margin"
        try:
            async with httpx.AsyncClient(
                verify=_SSL_CTX, headers=self._headers(credentials), timeout=10.0
            ) as client:
                res = await client.get(url)
        except Exception as exc:
            raise BrokerAdapterError(f"Unable to reach Upstox API: {exc}") from exc

        if res.status_code != 200:
            raise BrokerAdapterError(
                f"Upstox authentication failed (HTTP {res.status_code})."
            )
        equity = (res.json().get("data") or {}).get("equity") or {}
        cash = Decimal(str(equity.get("available_margin", "0"))).quantize(
            Decimal("0.0001")
        )
        return cash, "INR"

    async def place_order(
        self, credentials: dict, order: PlaceOrderRequest, clean_symbol: str
    ) -> str:
        self.validate_exchange(order.exchange)
        type_map = {
            OrderType.MARKET: "MARKET",
            OrderType.LIMIT: "LIMIT",
            OrderType.STOP_LOSS: "SL-M",
        }
        payload = {
            "quantity": int(order.quantity),
            "product": "D",
            "validity": "DAY",
            "price": float(order.limit_price or 0),
            "tag": "stockvision-ai",
            "instrument_token": f"{order.exchange.value}_EQ|{clean_symbol}",
            "order_type": type_map[order.order_type],
            "transaction_type": order.side.value,
            "disclosed_quantity": 0,
            "trigger_price": float(order.stop_price or 0),
            "is_amo": False,
        }
        url = f"{self.base_url}/order/place"
        try:
            async with httpx.AsyncClient(
                verify=_SSL_CTX, headers=self._headers(credentials), timeout=10.0
            ) as client:
                res = await client.post(url, json=payload)
        except Exception as exc:
            raise BrokerAdapterError(f"Upstox order submission failed: {exc}") from exc

        if res.status_code != 200:
            raise BrokerAdapterError(
                f"Upstox rejected order (HTTP {res.status_code}): {res.text}"
            )
        return str((res.json().get("data") or {}).get("order_id", ""))


BROKER_ADAPTERS: Dict[BrokerProviderCode, BaseBrokerAdapter] = {
    "ZERODHA": ZerodhaKiteAdapter(),
    "UPSTOX": UpstoxAdapter(),
    "ALPACA": AlpacaAdapter(),
}

BROKER_PROVIDER_CATALOG: List[BrokerProviderInfo] = [
    BrokerProviderInfo(
        provider="ZERODHA",
        display_name="Zerodha Kite Connect",
        supported_exchanges=[ExchangeCode.NSE, ExchangeCode.BSE],
        required_fields=["api_key", "access_token"],
        supports_paper_endpoint=False,
        description="Indian equity execution on NSE and BSE via Kite v3 REST API.",
    ),
    BrokerProviderInfo(
        provider="UPSTOX",
        display_name="Upstox Developer API",
        supported_exchanges=[ExchangeCode.NSE, ExchangeCode.BSE],
        required_fields=["access_token"],
        supports_paper_endpoint=False,
        description="Indian equity delivery & intraday routing on NSE/BSE via Upstox v2.",
    ),
    BrokerProviderInfo(
        provider="ALPACA",
        display_name="Alpaca Markets",
        supported_exchanges=[ExchangeCode.NASDAQ, ExchangeCode.NYSE],
        required_fields=["api_key", "api_secret"],
        supports_paper_endpoint=True,
        description="US equity execution on NASDAQ and NYSE (supports Alpaca live or sandbox endpoint).",
    ),
]
