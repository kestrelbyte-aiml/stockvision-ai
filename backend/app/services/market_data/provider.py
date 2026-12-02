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
    EarningsEventItem,
    FinancialPeriodRow,
    FundamentalProfile,
    HistoricalMarketResponse,
    MarketQuoteResponse,
)
from app.services.market_data.catalog import (
    get_market_status,
    lookup_instrument_meta,
)
from app.services.market_data.indicators import compute_indicators

ALLOWED_INTERVALS = {"1m", "5m", "15m", "1h", "1d", "1wk", "1mo"}
ALLOWED_PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"}

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
YAHOO_SUMMARY_URL = "https://query1.finance.yahoo.com/v10/finance/quoteSummary/{symbol}"
COINBASE_BASE_URL = "https://api.exchange.coinbase.com/products/{pair}"
COINBASE_GRANULARITY = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "1h": 3600,
    "1d": 86400,
}
YAHOO_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
}


def _raw_val(node: Any) -> Optional[float]:
    """Extract numeric `raw` field from Yahoo quoteSummary wrapper dicts."""
    if isinstance(node, dict):
        val = node.get("raw")
        return float(val) if isinstance(val, (int, float)) else None
    if isinstance(node, (int, float)):
        return float(node)
    return None


class MarketDataUnavailableError(Exception):
    """Raised when an upstream market data provider cannot return verified data."""


class YahooFinanceProvider:
    """Async market data adapter using Yahoo Finance API + OS truststore TLS."""

    source_name = "YahooFinance"
    feed_type = "DELAYED_OR_EOD"
    is_delayed = True

    def __init__(self, quote_ttl_seconds: int = 1, history_ttl_seconds: int = 45) -> None:
        self._quote_ttl = quote_ttl_seconds
        self._history_ttl = history_ttl_seconds
        self._fundamentals_ttl = 600
        self._quote_cache: Dict[str, Tuple[float, MarketQuoteResponse]] = {}
        self._coinbase_stats_cache: Dict[str, Tuple[float, dict[str, Any]]] = {}
        self._history_cache: Dict[str, Tuple[float, pd.DataFrame, str, datetime]] = {}
        self._fundamentals_cache: Dict[
            str, Tuple[float, FundamentalProfile, List[FinancialPeriodRow], Optional[EarningsEventItem]]
        ] = {}
        self._fx_cache: Dict[str, Tuple[float, float]] = {}
        self._tape_cache: Optional[Tuple[float, List[MarketQuoteResponse]]] = None
        self._crumb_cache: Optional[Tuple[float, str, Dict[str, str]]] = None
        self._ssl_context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self._loop_clients: Dict[int, httpx.AsyncClient] = {}

    def _get_http_client(self) -> httpx.AsyncClient:
        """Return a persistent pooled AsyncClient bound to the current running event loop."""
        loop_id = id(asyncio.get_running_loop())
        client = self._loop_clients.get(loop_id)
        if client is None or client.is_closed:
            client = httpx.AsyncClient(
                verify=self._ssl_context,
                headers=YAHOO_HEADERS,
                timeout=httpx.Timeout(12.0, connect=6.0),
                limits=httpx.Limits(max_connections=40, max_keepalive_connections=20),
                follow_redirects=True,
            )
            self._loop_clients[loop_id] = client
        return client

    async def _fetch_chart_payload(
        self, provider_symbol: str, interval: str, period: str
    ) -> dict[str, Any]:
        url = YAHOO_CHART_URL.format(symbol=provider_symbol)
        try:
            client = self._get_http_client()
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

    async def _get_yahoo_crumb(self) -> Optional[Tuple[str, Dict[str, str]]]:
        """Acquire a short-lived Yahoo Finance cookie + crumb for quoteSummary requests."""
        now_mono = time.monotonic()
        if self._crumb_cache and (now_mono - self._crumb_cache[0]) < 1800:
            return self._crumb_cache[1], self._crumb_cache[2]

        try:
            async with httpx.AsyncClient(
                verify=self._ssl_context,
                headers=YAHOO_HEADERS,
                timeout=10.0,
                follow_redirects=True,
            ) as client:
                cookie_resp = await client.get("https://fc.yahoo.com")
                cookies = dict(cookie_resp.cookies)
                if not cookies:
                    home_resp = await client.get("https://finance.yahoo.com/quote/AAPL")
                    cookies = dict(home_resp.cookies)
                crumb_resp = await client.get(
                    "https://query1.finance.yahoo.com/v1/test/getcrumb",
                )
                if crumb_resp.status_code == 200 and crumb_resp.text and "<" not in crumb_resp.text:
                    crumb = crumb_resp.text.strip()
                    self._crumb_cache = (now_mono, crumb, cookies)
                    return crumb, cookies
        except Exception:
            return None
        return None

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

    async def _get_coinbase_realtime_quote(
        self, symbol: str, exchange: ExchangeCode
    ) -> Optional[MarketQuoteResponse]:
        """Fetch live sub-second trade ticker + 24h stats from Coinbase Exchange for CRYPTO."""
        meta = lookup_instrument_meta(symbol, exchange)
        pair = meta.provider_symbol  # e.g. BTC-USD
        now_mono = time.monotonic()
        try:
            client = self._get_http_client()
            cb_headers = {"User-Agent": "STOCKVISION-AI/2.0", "Accept": "application/json"}
            ticker_task = client.get(
                COINBASE_BASE_URL.format(pair=pair) + "/ticker",
                headers=cb_headers,
                timeout=6.0,
            )
            stats_cached = self._coinbase_stats_cache.get(pair)
            if stats_cached and (now_mono - stats_cached[0]) < 20.0:
                t_resp = await ticker_task
                stats_data = stats_cached[1]
            else:
                t_resp, s_resp = await asyncio.gather(
                    ticker_task,
                    client.get(
                        COINBASE_BASE_URL.format(pair=pair) + "/stats",
                        headers=cb_headers,
                        timeout=6.0,
                    ),
                )
                stats_data = s_resp.json() if s_resp.status_code == 200 else {}
                if stats_data:
                    self._coinbase_stats_cache[pair] = (now_mono, stats_data)

            if t_resp.status_code != 200:
                return None
            t_data = t_resp.json()
            price_raw = t_data.get("price")
            if price_raw is None:
                return None

            last_price = float(price_raw)
            prev_open = float(stats_data.get("open") or last_price)
            day_high = float(stats_data["high"]) if stats_data.get("high") else None
            day_low = float(stats_data["low"]) if stats_data.get("low") else None
            raw_vol = stats_data.get("volume") or t_data.get("volume")
            vol = int(float(raw_vol)) if raw_vol else None

            time_str = t_data.get("time")
            if time_str:
                as_of = datetime.fromisoformat(str(time_str).replace("Z", "+00:00"))
            else:
                as_of = datetime.now(timezone.utc)

            chg = round(last_price - prev_open, 4)
            chg_pct = round((chg / prev_open) * 100.0, 2) if prev_open else 0.0
            return MarketQuoteResponse(
                symbol=meta.symbol,
                exchange=meta.exchange,
                provider_symbol=meta.provider_symbol,
                name=meta.name,
                currency=meta.currency,
                sector=meta.sector,
                market_region=meta.market_region,
                last_price=round(last_price, 4),
                previous_close=round(prev_open, 4),
                change=chg,
                change_percent=chg_pct,
                day_high=round(day_high, 4) if day_high is not None else None,
                day_low=round(day_low, 4) if day_low is not None else None,
                day_open=round(prev_open, 4),
                fifty_two_week_high=None,
                fifty_two_week_low=None,
                volume=vol,
                as_of_utc=as_of,
                market_status="OPEN",
                source="CoinbaseExchange",
                feed_type="REALTIME_LIVE",
                is_delayed=False,
            )
        except Exception:
            return None

    async def _get_coinbase_candles(
        self, symbol: str, exchange: ExchangeCode, interval: str
    ) -> Optional[pd.DataFrame]:
        gran = COINBASE_GRANULARITY.get(interval)
        if not gran:
            return None
        meta = lookup_instrument_meta(symbol, exchange)
        try:
            client = self._get_http_client()
            resp = await client.get(
                COINBASE_BASE_URL.format(pair=meta.provider_symbol) + "/candles",
                params={"granularity": gran},
                headers={"User-Agent": "STOCKVISION-AI/2.0", "Accept": "application/json"},
                timeout=8.0,
            )
            if resp.status_code != 200:
                return None
            rows = resp.json()
            if not isinstance(rows, list) or not rows:
                return None
            # Coinbase schema: [time, low, high, open, close, volume]
            df = pd.DataFrame(rows, columns=["time", "Low", "High", "Open", "Close", "Volume"])
            df = df.sort_values("time").reset_index(drop=True)
            df["time"] = df["time"].astype(int)
            for col in ("Open", "High", "Low", "Close", "Volume"):
                df[col] = df[col].astype(float)
            return df
        except Exception:
            return None

    async def get_quote(
        self, symbol: str, exchange: ExchangeCode
    ) -> MarketQuoteResponse:
        meta = lookup_instrument_meta(symbol, exchange)
        cache_key = meta.provider_symbol
        now_mono = time.monotonic()
        cached = self._quote_cache.get(cache_key)
        if cached and (now_mono - cached[0]) < self._quote_ttl:
            return cached[1]

        if exchange == ExchangeCode.CRYPTO:
            cb_quote = await self._get_coinbase_realtime_quote(meta.symbol, exchange)
            if cb_quote is not None:
                self._quote_cache[cache_key] = (now_mono, cb_quote)
                return cb_quote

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
        w52_high = (
            round(float(chart_meta["fiftyTwoWeekHigh"]), 4)
            if chart_meta.get("fiftyTwoWeekHigh") is not None
            else None
        )
        w52_low = (
            round(float(chart_meta["fiftyTwoWeekLow"]), 4)
            if chart_meta.get("fiftyTwoWeekLow") is not None
            else None
        )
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
            sector=meta.sector,
            market_region=meta.market_region,
            last_price=round(last_price, 4),
            previous_close=round(prev_close, 4),
            change=change,
            change_percent=change_pct,
            day_high=round(day_high, 4) if day_high is not None else None,
            day_low=round(day_low, 4) if day_low is not None else None,
            day_open=round(day_open, 4) if day_open is not None else None,
            fifty_two_week_high=w52_high,
            fifty_two_week_low=w52_low,
            volume=volume,
            as_of_utc=as_of,
            market_status=get_market_status(exchange, symbol=meta.symbol),
            source=self.source_name,
            feed_type=feed_type,
            is_delayed=is_delayed,
        )
        self._quote_cache[cache_key] = (now_mono, quote)
        return quote

    async def get_fundamentals_and_financials(
        self, symbol: str, exchange: ExchangeCode
    ) -> Tuple[FundamentalProfile, List[FinancialPeriodRow], Optional[EarningsEventItem]]:
        """Fetch real company fundamentals & income/balance history when upstream allows."""
        meta = lookup_instrument_meta(symbol, exchange)
        if exchange in (ExchangeCode.FOREX, ExchangeCode.INDEX, ExchangeCode.CRYPTO):
            return (
                FundamentalProfile(
                    available=False,
                    source=self.source_name,
                    unavailable_reason=f"Corporate fundamentals do not apply to {exchange.value} instruments.",
                ),
                [],
                None,
            )

        cache_key = meta.provider_symbol
        now_mono = time.monotonic()
        cached = self._fundamentals_cache.get(cache_key)
        if cached and (now_mono - cached[0]) < self._fundamentals_ttl:
            return cached[1], cached[2], cached[3]

        crumb_data = await self._get_yahoo_crumb()
        modules = ",".join(
            [
                "assetProfile",
                "summaryDetail",
                "defaultKeyStatistics",
                "financialData",
                "calendarEvents",
                "incomeStatementHistory",
                "balanceSheetHistory",
            ]
        )
        params: Dict[str, str] = {"modules": modules}
        cookies: Dict[str, str] = {}
        if crumb_data:
            params["crumb"] = crumb_data[0]
            cookies = crumb_data[1]

        try:
            async with httpx.AsyncClient(
                verify=self._ssl_context,
                headers=YAHOO_HEADERS,
                cookies=cookies,
                timeout=10.0,
            ) as client:
                resp = await client.get(
                    YAHOO_SUMMARY_URL.format(symbol=meta.provider_symbol),
                    params=params,
                )
            if resp.status_code != 200:
                profile = FundamentalProfile(
                    available=False,
                    source=self.source_name,
                    unavailable_reason=f"Upstream fundamentals feed returned HTTP {resp.status_code} for {meta.provider_symbol}.",
                )
                return profile, [], None

            payload = resp.json()
            results = (payload.get("quoteSummary") or {}).get("result") or []
            if not results:
                profile = FundamentalProfile(
                    available=False,
                    source=self.source_name,
                    unavailable_reason=f"No fundamental profile returned for {meta.provider_symbol}.",
                )
                return profile, [], None

            res = results[0]
            ap = res.get("assetProfile") or {}
            sd = res.get("summaryDetail") or {}
            ks = res.get("defaultKeyStatistics") or {}
            fd = res.get("financialData") or {}
            cal = (res.get("calendarEvents") or {}).get("earnings") or {}

            profile = FundamentalProfile(
                available=True,
                source=f"{self.source_name} quoteSummary",
                long_business_summary=ap.get("longBusinessSummary"),
                sector=ap.get("sector") or meta.sector,
                industry=ap.get("industry"),
                website=ap.get("website"),
                country=ap.get("country"),
                employees=int(ap["fullTimeEmployees"]) if ap.get("fullTimeEmployees") else None,
                market_cap=_raw_val(sd.get("marketCap")),
                trailing_pe=_raw_val(sd.get("trailingPE")),
                forward_pe=_raw_val(sd.get("forwardPE")) or _raw_val(ks.get("forwardPE")),
                price_to_book=_raw_val(ks.get("priceToBook")),
                dividend_yield=_raw_val(sd.get("dividendYield")),
                beta=_raw_val(sd.get("beta")) or _raw_val(ks.get("beta")),
                roe=_raw_val(fd.get("returnOnEquity")),
                profit_margin=_raw_val(fd.get("profitMargins")),
                operating_margin=_raw_val(fd.get("operatingMargins")),
                revenue_growth=_raw_val(fd.get("revenueGrowth")),
                earnings_growth=_raw_val(fd.get("earningsGrowth")),
                debt_to_equity=_raw_val(fd.get("debtToEquity")),
                current_ratio=_raw_val(fd.get("currentRatio")),
                free_cash_flow=_raw_val(fd.get("freeCashflow")),
                target_mean_price=_raw_val(fd.get("targetMeanPrice")),
                recommendation_key=fd.get("recommendationKey"),
            )

            income_rows = (res.get("incomeStatementHistory") or {}).get("incomeStatementHistory") or []
            bs_rows = (res.get("balanceSheetHistory") or {}).get("balanceSheetStatements") or []
            bs_by_date: Dict[str, dict] = {}
            for row in bs_rows:
                dt_str = (row.get("endDate") or {}).get("fmt")
                if dt_str:
                    bs_by_date[dt_str] = row

            financials: List[FinancialPeriodRow] = []
            for row in income_rows:
                dt_str = (row.get("endDate") or {}).get("fmt")
                if not dt_str:
                    continue
                bs = bs_by_date.get(dt_str) or {}
                financials.append(
                    FinancialPeriodRow(
                        period_end=dt_str,
                        total_revenue=_raw_val(row.get("totalRevenue")),
                        gross_profit=_raw_val(row.get("grossProfit")),
                        operating_income=_raw_val(row.get("operatingIncome")),
                        net_income=_raw_val(row.get("netIncome")),
                        total_assets=_raw_val(bs.get("totalAssets")),
                        total_debt=_raw_val(bs.get("longTermDebt")),
                    )
                )

            earnings_item: Optional[EarningsEventItem] = None
            edates = cal.get("earningsDate") or []
            if edates and isinstance(edates[0], dict) and edates[0].get("fmt"):
                earnings_item = EarningsEventItem(
                    symbol=meta.symbol,
                    exchange=meta.exchange,
                    name=meta.name,
                    earnings_date=edates[0]["fmt"],
                    eps_estimate=_raw_val(cal.get("earningsAverage")),
                    source=f"{self.source_name} calendarEvents",
                )

            self._fundamentals_cache[cache_key] = (
                now_mono,
                profile,
                financials,
                earnings_item,
            )
            return profile, financials, earnings_item
        except Exception as exc:
            profile = FundamentalProfile(
                available=False,
                source=self.source_name,
                unavailable_reason=f"Fundamental data unavailable for {meta.provider_symbol}: {exc}",
            )
            return profile, [], None

    async def get_ticker_tape(self) -> List[MarketQuoteResponse]:
        """Fetch live verified quotes across Indian & US indices, equities, crypto, and forex."""
        now_mono = time.monotonic()
        if self._tape_cache and (now_mono - self._tape_cache[0]) < 10.0:
            return self._tape_cache[1]

        targets = [
            ("NIFTY50", ExchangeCode.INDEX),
            ("SENSEX", ExchangeCode.INDEX),
            ("SP500", ExchangeCode.INDEX),
            ("BTCUSD", ExchangeCode.CRYPTO),
            ("RELIANCE", ExchangeCode.NSE),
            ("TCS", ExchangeCode.NSE),
            ("AAPL", ExchangeCode.NASDAQ),
            ("NVDA", ExchangeCode.NASDAQ),
            ("USDINR", ExchangeCode.FOREX),
            ("EURUSD", ExchangeCode.FOREX),
        ]

        async def _safe_fetch(sym: str, ex: ExchangeCode) -> Optional[MarketQuoteResponse]:
            try:
                return await self.get_quote(sym, ex)
            except Exception:
                return None

        results = await asyncio.gather(*(_safe_fetch(s, e) for s, e in targets))
        items = [q for q in results if q is not None]
        if items:
            self._tape_cache = (now_mono, items)
        return items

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
            df, resolved_name, as_of, used_source, used_feed, used_delayed = (
                cached[1],
                cached[2],
                cached[3],
                self.source_name,
                self.feed_type,
                self.is_delayed,
            )
            if exchange == ExchangeCode.CRYPTO and interval in COINBASE_GRANULARITY:
                used_source = "CoinbaseExchange"
                used_feed = "REALTIME_LIVE"
                used_delayed = False
        else:
            df = pd.DataFrame()
            used_source = self.source_name
            used_feed = self.feed_type
            used_delayed = self.is_delayed
            resolved_name = meta.name

            if exchange == ExchangeCode.CRYPTO and interval in COINBASE_GRANULARITY and period in ("1d", "5d", "1mo"):
                cb_df = await self._get_coinbase_candles(meta.symbol, exchange, interval)
                if cb_df is not None and not cb_df.empty:
                    df = cb_df
                    used_source = "CoinbaseExchange"
                    used_feed = "REALTIME_LIVE"
                    used_delayed = False

            if df.empty:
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
            market_status=get_market_status(exchange, symbol=meta.symbol),
            source=used_source,
            feed_type=used_feed,
            is_delayed=used_delayed,
            as_of_utc=as_of,
            candles=candles,
            indicators=indicator_bundle,
        )


market_data_provider = YahooFinanceProvider()
