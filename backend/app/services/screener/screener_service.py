"""Multi-market technical stock screener powered by verified OHLCV data."""

import asyncio
from typing import Dict, List, Optional, Tuple
import time

from app.db.models import ExchangeCode
from app.schemas.screener import ScreenerItemResponse, ScreenerResponse
from app.services.market_data.catalog import (
    CURATED_INSTRUMENTS,
    infer_region,
    to_provider_symbol,
)
from app.services.market_data.provider import market_data_provider

_SCREENER_CACHE: Dict[str, Tuple[float, ScreenerResponse]] = {}
_SCREENER_TTL_SECONDS = 90.0


def _latest_valid(points: list) -> Optional[float]:
    for pt in reversed(points):
        if pt.value is not None:
            return pt.value
    return None


async def run_stock_screener(
    region: Optional[str] = None,
    exchange: Optional[ExchangeCode] = None,
    sector: Optional[str] = None,
    search: Optional[str] = None,
    min_rsi: Optional[float] = None,
    max_rsi: Optional[float] = None,
    trend: Optional[str] = None,
    min_change_pct: Optional[float] = None,
    max_change_pct: Optional[float] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_volume: Optional[int] = None,
    sort_by: str = "abs_change",
    sort_dir: str = "desc",
) -> ScreenerResponse:
    """Screen Indian, International, Index, Crypto, and Forex instruments using verified technical indicators."""
    cache_key = f"{region}|{exchange}|{sector}|{search}|{min_rsi}|{max_rsi}|{trend}|{min_change_pct}|{max_change_pct}|{min_price}|{max_price}|{min_volume}|{sort_by}|{sort_dir}"
    now_mono = time.monotonic()
    cached = _SCREENER_CACHE.get(cache_key)
    if cached and (now_mono - cached[0]) < _SCREENER_TTL_SECONDS:
        return cached[1]

    candidates = []
    q_search = search.strip().upper() if search else ""
    q_sector = sector.strip().upper() if sector and sector.upper() != "ALL" else ""
    for item in CURATED_INSTRUMENTS:
        ex: ExchangeCode = item["exchange"]
        if exchange is not None and ex != exchange:
            continue
        # Avoid scanning duplicate BSE shadows when scanning ALL unless BSE is explicitly chosen
        if exchange is None and ex == ExchangeCode.BSE:
            continue
        reg = infer_region(ex, item["symbol"])
        if region and region.upper() != "ALL" and reg != region.upper():
            continue
        if q_sector and q_sector not in (item.get("sector") or "").upper():
            continue
        if q_search and q_search not in item["symbol"] and q_search not in item["name"].upper():
            continue
        candidates.append(item)

    semaphore = asyncio.Semaphore(24)
    unavailable_count = 0

    async def scan_one(item: dict) -> Optional[ScreenerItemResponse]:
        nonlocal unavailable_count
        symbol: str = item["symbol"]
        ex: ExchangeCode = item["exchange"]
        async with semaphore:
            try:
                hist = await market_data_provider.get_historical_candles(
                    symbol=symbol,
                    exchange=ex,
                    interval="1d",
                    period="3mo",
                    indicators={"sma20", "sma50", "rsi14", "macd"},
                )
            except Exception:
                unavailable_count += 1
                return None

        if len(hist.candles) < 2:
            unavailable_count += 1
            return None

        last_bar = hist.candles[-1]
        prev_bar = hist.candles[-2]
        change_pct = (
            round(((last_bar.close - prev_bar.close) / prev_bar.close) * 100, 2)
            if prev_bar.close
            else 0.0
        )

        rsi14 = _latest_valid(hist.indicators.rsi14)
        sma20 = _latest_valid(hist.indicators.sma20)
        sma50 = _latest_valid(hist.indicators.sma50)
        macd_hist: Optional[float] = None
        for pt in reversed(hist.indicators.macd):
            if pt.histogram is not None:
                macd_hist = pt.histogram
                break

        if sma20 is not None and sma50 is not None:
            if last_bar.close > sma20 and sma20 > sma50:
                trend_bias = "BULLISH"
            elif last_bar.close < sma20 and sma20 < sma50:
                trend_bias = "BEARISH"
            else:
                trend_bias = "NEUTRAL"
        elif sma20 is not None:
            trend_bias = "BULLISH" if last_bar.close > sma20 else "BEARISH"
        else:
            trend_bias = "NEUTRAL"

        return ScreenerItemResponse(
            symbol=symbol,
            exchange=ex,
            provider_symbol=to_provider_symbol(symbol, ex),
            name=item["name"],
            sector=item.get("sector"),
            currency=item["currency"],
            market_region=infer_region(ex, symbol),
            last_price=last_bar.close,
            change_percent=change_pct,
            volume=int(last_bar.volume),
            rsi14=round(rsi14, 2) if rsi14 is not None else None,
            sma20=round(sma20, 2) if sma20 is not None else None,
            sma50=round(sma50, 2) if sma50 is not None else None,
            macd_histogram=round(macd_hist, 4) if macd_hist is not None else None,
            trend_bias=trend_bias,
            source=hist.source,
            feed_type=hist.feed_type,
            as_of_utc=hist.as_of_utc,
        )

    scanned_raw = await asyncio.gather(*(scan_one(c) for c in candidates))
    items: List[ScreenerItemResponse] = [row for row in scanned_raw if row is not None]

    # Apply screening filters
    filtered: List[ScreenerItemResponse] = []
    normalized_trend = trend.upper() if trend else "ALL"

    for row in items:
        if min_rsi is not None and (row.rsi14 is None or row.rsi14 < min_rsi):
            continue
        if max_rsi is not None and (row.rsi14 is None or row.rsi14 > max_rsi):
            continue
        if min_change_pct is not None and row.change_percent < min_change_pct:
            continue
        if max_change_pct is not None and row.change_percent > max_change_pct:
            continue
        if min_price is not None and row.last_price < min_price:
            continue
        if max_price is not None and row.last_price > max_price:
            continue
        if min_volume is not None and (row.volume or 0) < min_volume:
            continue
        if normalized_trend == "ABOVE_SMA20" and (
            row.sma20 is None or row.last_price <= row.sma20
        ):
            continue
        if normalized_trend == "ABOVE_SMA50" and (
            row.sma50 is None or row.last_price <= row.sma50
        ):
            continue
        if normalized_trend == "GOLDEN_CROSS" and (
            row.sma20 is None or row.sma50 is None or row.sma20 <= row.sma50
        ):
            continue
        if normalized_trend == "BULLISH_MACD" and (
            row.macd_histogram is None or row.macd_histogram <= 0
        ):
            continue
        filtered.append(row)

    reverse = sort_dir.lower() != "asc"
    key_map = {
        "price": lambda x: x.last_price,
        "change_percent": lambda x: x.change_percent,
        "volume": lambda x: x.volume or 0,
        "rsi14": lambda x: x.rsi14 if x.rsi14 is not None else -1.0,
        "symbol": lambda x: x.symbol,
        "abs_change": lambda x: abs(x.change_percent),
    }
    sort_fn = key_map.get(sort_by.lower(), key_map["abs_change"])
    filtered.sort(key=sort_fn, reverse=reverse)

    resp = ScreenerResponse(
        total_scanned=len(candidates),
        matched_count=len(filtered),
        unavailable_count=unavailable_count,
        source=market_data_provider.source_name,
        feed_type=market_data_provider.feed_type,
        items=filtered,
    )
    _SCREENER_CACHE[cache_key] = (now_mono, resp)
    return resp
