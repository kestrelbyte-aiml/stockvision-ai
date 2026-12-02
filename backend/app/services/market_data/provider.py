"""Verified market data provider adapter (Yahoo Finance) with OS truststore TLS & TTL caching."""

import asyncio
import ssl
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
import pandas as pd
import truststore

from app.db.models import ExchangeCode
from app.schemas.markets import (
    CandleBar,
    HistoricalMarketResponse,
    MarketQuoteResponse,
)
from app.services.market_data.catalog import (
    get_market_status,
    lookup_instrument_meta,
)
from app.services.market_data.indicators import compute_indicators

ALLOWED_INTERVALS = {"1m", "5m", "15m", "1h", "1d", "1wk"}
ALLOWED_PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"}

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
YAHOO_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) STOCKVISION-AI/1.0",
    "Accept": "application/json",
}


class MarketDataUnavailableError(Exception):
    """Raised when an upstream market data provider cannot return verified data."""


class YahooFinanceProvider:
    """Async market data adapter using Yahoo Finance chart API + OS truststore TLS."""

    source_name = "YahooFinance"
    feed_type = "DELAYED_OR_EOD"
    is_delayed = True

    def __init__(self, quote_ttl_seconds: int = 3, history_ttl_seconds: int = 20) -> None:
        self._quote_ttl = quote_ttl_seconds
        self._history_ttl = history_ttl_seconds
        self._quote_cache: Dict[str, Tuple[float, MarketQuoteResponse]] = {}
        self._history_cache: Dict[
            str, Tuple[float, pd.DataFrame, str, datetime]
        ] = {}
        self._fx_cache: Dict[str, Tuple[float, float]] = {}
        self._ssl_context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

    async def _fetch_chart_payload(
        self, provider_symbol: str, interval: str, period: str
    ) -> dict[str, Any]:
        url = YAHOO_CHART_URL.format(symbol=provider_symbol)
        try:
            async with httpx.AsyncClient(
                verify=self._ssl_context, headers=YAHOO_HEADERS, timeout=12.0
            ) as client:
                response = await client.get(
                    url, params={"interval": interval, "range": period}
                )
        except Exception as exc:
            raise MarketDataUnavailableError(
                f"Failed to contact {self.source_name} for {provider_symbol}: {exc}"
            ) from exc

        if response.status_code != 200:
            raise MarketDataUnavailableError(
                f"{self.source_name} returned HTTP {response.status_code} for {provider_symbol}."
            )

        payload = response.json()
        chart = payload.get("chart") or {}
        if chart.get("error"):
            err_desc = chart["error"].get("description") or "Unknown provider error"
            raise MarketDataUnavailableError(
                f"{self.source_name} error for {provider_symbol}: {err_desc}"
            )

        results = chart.get("result") or []
        if not results:
            raise MarketDataUnavailableError(
                f"No verified data returned by {self.source_name} for {provider_symbol}."
            )
        return results[0]

    @staticmethod
    def _chart_result_to_dataframe(result: dict[str, Any]) -> pd.DataFrame:
        timestamps = result.get("timestamp") or []
        indicators = (result.get("indicators") or {}).get("quote") or []
        if not timestamps or not indicators:
            return pd.DataFrame()

        quote = indicators[0]
        df = pd.DataFrame(
            {
                "time": timestamps,
                "Open": quote.get("open"),
                "High": quote.get("high"),
                "Low": quote.get("low"),
                "Close": quote.get("close"),
                "Volume": quote.get("volume"),
            }
        )
        df = df.dropna(subset=["time", "Open", "High", "Low", "Close"]).copy()
        if df.empty:
            return pd.DataFrame()

        df["time"] = df["time"].astype(int)
        df["Volume"] = df["Volume"].fillna(0.0).astype(float)
        return df.reset_index(drop=True)

    async def get_quote(
        self, symbol: str, exchange: ExchangeCode
    ) -> MarketQuoteResponse:
        meta = lookup_instrument_meta(symbol, exchange)
        cache_key = meta.provider_symbol
        now_mono = time.monotonic()
        cached = self._quote_cache.get(cache_key)
        if cached and (now_mono - cached[0]) < self._quote_ttl:
            return cached[1]

        try:
            result = await self._fetch_chart_payload(
                meta.provider_symbol, interval="1m", period="1d"
            )
            df = self._chart_result_to_dataframe(result)
            if df.empty and (result.get("meta") or {}).get("regularMarketPrice") is None:
                raise MarketDataUnavailableError("Empty 1m intraday frame")
        except MarketDataUnavailableError:
            result = await self._fetch_chart_payload(
                meta.provider_symbol, interval="1d", period="5d"
            )
            df = self._chart_result_to_dataframe(result)

        chart_meta: dict[str, Any] = result.get("meta") or {}

        if df.empty and chart_meta.get("regularMarketPrice") is None:
            raise MarketDataUnavailableError(
                f"No verified quote data returned by {self.source_name} for {meta.provider_symbol}."
            )

        last_row = df.iloc[-1] if not df.empty else None
        last_price = float(
            chart_meta.get("regularMarketPrice")
            or (last_row["Close"] if last_row is not None else 0.0)
        )
        prev_close = float(
            chart_meta.get("previousClose")
            or chart_meta.get("chartPreviousClose")
            or (
                float(df.iloc[-2]["Close"])
                if len(df) >= 2
                else float(last_row["Open"])
            )
        )
        day_high = (
            float(chart_meta["regularMarketDayHigh"])
            if chart_meta.get("regularMarketDayHigh") is not None
            else (float(last_row["High"]) if last_row is not None else None)
        )
        day_low = (
            float(chart_meta["regularMarketDayLow"])
            if chart_meta.get("regularMarketDayLow") is not None
            else (float(last_row["Low"]) if last_row is not None else None)
        )
        day_open = float(last_row["Open"]) if last_row is not None else None
        raw_vol = chart_meta.get("regularMarketVolume")
        volume = (
            int(raw_vol)
            if raw_vol is not None
            else (int(last_row["Volume"]) if last_row is not None else None)
        )

        market_ts = chart_meta.get("regularMarketTime") or (
            int(last_row["time"]) if last_row is not None else int(time.time())
        )
        as_of = datetime.fromtimestamp(int(market_ts), tz=timezone.utc)
        resolved_name = (
            chart_meta.get("longName")
            or chart_meta.get("shortName")
            or meta.name
        )

        change = round(last_price - prev_close, 4)
        change_pct = round((change / prev_close) * 100, 2) if prev_close else 0.0
        age_seconds = abs((datetime.now(timezone.utc) - as_of).total_seconds())
        is_realtime_fresh = age_seconds <= 180
        feed_type = "REALTIME_INTRADAY" if is_realtime_fresh else self.feed_type
        is_delayed = not is_realtime_fresh

        quote = MarketQuoteResponse(
            symbol=meta.symbol,
            exchange=meta.exchange,
            provider_symbol=meta.provider_symbol,
            name=resolved_name,
            currency=meta.currency,
            last_price=round(last_price, 4),
            previous_close=round(prev_close, 4),
            change=change,
            change_percent=change_pct,
            day_high=round(day_high, 4) if day_high is not None else None,
            day_low=round(day_low, 4) if day_low is not None else None,
            day_open=round(day_open, 4) if day_open is not None else None,
            volume=volume,
            as_of_utc=as_of,
            market_status=get_market_status(exchange),
            source=self.source_name,
            feed_type=feed_type,
            is_delayed=is_delayed,
        )
        self._quote_cache[cache_key] = (now_mono, quote)
        return quote

    async def get_ticker_tape(self) -> List[MarketQuoteResponse]:
        """Fetch live verified quotes for flagship India, US, and Forex instruments."""
        targets = [
            ("RELIANCE", ExchangeCode.NSE),
            ("TCS", ExchangeCode.NSE),
            ("HDFCBANK", ExchangeCode.NSE),
            ("AAPL", ExchangeCode.NASDAQ),
            ("NVDA", ExchangeCode.NASDAQ),
            ("USDINR", ExchangeCode.FOREX),
            ("EURUSD", ExchangeCode.FOREX),
            ("GBPUSD", ExchangeCode.FOREX),
        ]

        async def _safe_fetch(sym: str, ex: ExchangeCode) -> Optional[MarketQuoteResponse]:
            try:
                return await self.get_quote(sym, ex)
            except Exception:
                return None

        results = await asyncio.gather(*(_safe_fetch(s, e) for s, e in targets))
        return [q for q in results if q is not None]

    async def get_fx_rate(self, from_currency: str, to_currency: str) -> float:
        """Retrieve verified spot FX conversion rate (e.g. USD -> INR)."""
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()
        if src == dst:
            return 1.0

        pair = f"{src}{dst}=X"
        now_mono = time.monotonic()
        cached = self._fx_cache.get(pair)
        if cached and (now_mono - cached[0]) < 300:
            return cached[1]

        result = await self._fetch_chart_payload(pair, interval="1d", period="5d")
        chart_meta: dict[str, Any] = result.get("meta") or {}
        rate = chart_meta.get("regularMarketPrice")
        if rate is None:
            df = self._chart_result_to_dataframe(result)
            if not df.empty:
                rate = float(df.iloc[-1]["Close"])

        if rate is None or float(rate) <= 0:
            raise MarketDataUnavailableError(
                f"Unable to retrieve verified FX rate for {src}/{dst}."
            )

        rate_float = round(float(rate), 4)
        self._fx_cache[pair] = (now_mono, rate_float)
        return rate_float

    async def get_historical_candles(
        self,
        symbol: str,
        exchange: ExchangeCode,
        interval: str = "1d",
        period: str = "6mo",
        indicators: Optional[Set[str]] = None,
    ) -> HistoricalMarketResponse:
        if interval not in ALLOWED_INTERVALS:
            raise ValueError(f"Unsupported interval '{interval}'.")
        if period not in ALLOWED_PERIODS:
            raise ValueError(f"Unsupported period '{period}'.")

        meta = lookup_instrument_meta(symbol, exchange)
        cache_key = f"{meta.provider_symbol}:{interval}:{period}"
        now_mono = time.monotonic()
        cached = self._history_cache.get(cache_key)

        if cached and (now_mono - cached[0]) < self._history_ttl:
            df, resolved_name, as_of = cached[1], cached[2], cached[3]
        else:
            result = await self._fetch_chart_payload(
                meta.provider_symbol, interval=interval, period=period
            )
            df = self._chart_result_to_dataframe(result)
            if df.empty:
                raise MarketDataUnavailableError(
                    f"No verified historical candles returned by {self.source_name} for {meta.provider_symbol}."
                )
            chart_meta: dict[str, Any] = result.get("meta") or {}
            resolved_name = (
                chart_meta.get("longName")
                or chart_meta.get("shortName")
                or meta.name
            )
            as_of = datetime.fromtimestamp(int(df.iloc[-1]["time"]), tz=timezone.utc)
            self._history_cache[cache_key] = (now_mono, df, resolved_name, as_of)

        candles = [
            CandleBar(
                time=int(row["time"]),
                open=round(float(row["Open"]), 4),
                high=round(float(row["High"]), 4),
                low=round(float(row["Low"]), 4),
                close=round(float(row["Close"]), 4),
                volume=round(float(row["Volume"]), 2),
            )
            for row in df.to_dict(orient="records")
        ]

        indicator_bundle = compute_indicators(df, requested=indicators)

        return HistoricalMarketResponse(
            symbol=meta.symbol,
            exchange=meta.exchange,
            provider_symbol=meta.provider_symbol,
            name=resolved_name,
            currency=meta.currency,
            interval=interval,
            period=period,
            market_status=get_market_status(exchange),
            source=self.source_name,
            feed_type=self.feed_type,
            is_delayed=self.is_delayed,
            as_of_utc=as_of,
            candles=candles,
            indicators=indicator_bundle,
        )


market_data_provider = YahooFinanceProvider()
