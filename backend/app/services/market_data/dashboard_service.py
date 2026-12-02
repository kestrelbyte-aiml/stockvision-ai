"""Advanced Market Dashboard, multi-stock comparison, and Stock Detail aggregator."""

import asyncio
import ssl
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np
import pandas as pd
import truststore
from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ExchangeCode, ForecastRun
from app.schemas.markets import (
    AdvancedDashboardResponse,
    EarningsEventItem,
    HeatmapTile,
    IndicatorPoint,
    InstitutionalFeedBlock,
    MarketQuoteResponse,
    SectorPerformanceItem,
    StockComparisonItem,
    StockComparisonResponse,
    StockDetailResponse,
    UnusualVolumeItem,
)
from app.services.forecasting.dna import build_stock_dna_and_xai
from app.services.market_data.catalog import CURATED_INSTRUMENTS, clean_canonical_symbol, lookup_instrument_meta
from app.services.market_data.provider import MarketDataUnavailableError, market_data_provider
from app.services.news.news_service import fetch_market_news_sentiment

_DASHBOARD_CACHE: Optional[Tuple[float, AdvancedDashboardResponse]] = None
_DASHBOARD_TTL_SECONDS = 90
_NSE_CACHE: Optional[Tuple[float, Tuple[InstitutionalFeedBlock, InstitutionalFeedBlock]]] = None
_SSL_CTX = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


async def _fetch_nse_institutional_feeds() -> Tuple[InstitutionalFeedBlock, InstitutionalFeedBlock]:
    """Attempt verified NSE public FII/DII and IPO endpoints with strict honesty on unavailability."""
    global _NSE_CACHE
    now_mono = time.monotonic()
    if _NSE_CACHE is not None and (now_mono - _NSE_CACHE[0]) < 300:
        return _NSE_CACHE[1]

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json,text/plain,*/*",
        "Referer": "https://www.nseindia.com/",
    }
    fii_block = InstitutionalFeedBlock(
        available=False,
        status="INTEGRATION_REQUIRED",
        source="NSE India Public API",
        message="NSE institutional FII/DII endpoint requires an interactive browser cookie or licensed NSE data feed; unverified numbers are never fabricated.",
        items=[],
    )
    ipo_block = InstitutionalFeedBlock(
        available=False,
        status="INTEGRATION_REQUIRED",
        source="NSE India Public API",
        message="NSE current IPO feed requires an authorized exchange/vendor endpoint; configure a verified IPO data provider to populate live issue schedules.",
        items=[],
    )
    try:
        async with httpx.AsyncClient(
            verify=_SSL_CTX, headers=headers, timeout=2.5, follow_redirects=True
        ) as client:
            await client.get("https://www.nseindia.com")
            try:
                r_fii = await client.get(
                    "https://www.nseindia.com/api/fiidiiTradeReact"
                )
                if r_fii.status_code == 200 and r_fii.headers.get("content-type", "").startswith("application/json"):
                    data = r_fii.json()
                    if isinstance(data, list) and data:
                        fii_block = InstitutionalFeedBlock(
                            available=True,
                            status="VERIFIED",
                            source="NSE India Public API",
                            message="Verified FII/DII daily cash market activity reported by NSE India.",
                            items=data[:10],
                        )
            except Exception:
                pass

            try:
                r_ipo = await client.get(
                    "https://www.nseindia.com/api/ipo-current-issue"
                )
                if r_ipo.status_code == 200 and r_ipo.headers.get("content-type", "").startswith("application/json"):
                    data = r_ipo.json()
                    if isinstance(data, list) and data:
                        ipo_block = InstitutionalFeedBlock(
                            available=True,
                            status="VERIFIED",
                            source="NSE India Public API",
                            message="Verified active public issues reported by NSE India.",
                            items=data[:10],
                        )
            except Exception:
                pass
    except Exception:
        pass
    pair = (fii_block, ipo_block)
    _NSE_CACHE = (now_mono, pair)
    return pair


async def get_advanced_dashboard(force_refresh: bool = False) -> AdvancedDashboardResponse:
    """Build market-wide overview across global indices, crypto, movers, sectors, and heatmap."""
    global _DASHBOARD_CACHE
    now_mono = time.monotonic()
    if (
        not force_refresh
        and _DASHBOARD_CACHE is not None
        and (now_mono - _DASHBOARD_CACHE[0]) < _DASHBOARD_TTL_SECONDS
    ):
        return _DASHBOARD_CACHE[1]

    index_targets = [
        (item["symbol"], item["exchange"])
        for item in CURATED_INSTRUMENTS
        if item["exchange"] == ExchangeCode.INDEX
    ]
    crypto_targets = [
        (item["symbol"], item["exchange"])
        for item in CURATED_INSTRUMENTS
        if item["exchange"] == ExchangeCode.CRYPTO
    ]
    equity_items = [
        item
        for item in CURATED_INSTRUMENTS
        if item["exchange"] in (ExchangeCode.NSE, ExchangeCode.NASDAQ, ExchangeCode.NYSE)
    ]

    sem = asyncio.Semaphore(24)

    async def _safe_quote(sym: str, ex: ExchangeCode) -> Optional[MarketQuoteResponse]:
        async with sem:
            try:
                return await market_data_provider.get_quote(sym, ex)
            except Exception:
                return None

    async def _safe_equity_snapshot(
        item: dict,
    ) -> Optional[Tuple[dict, MarketQuoteResponse, float, Optional[float], Optional[float]]]:
        async with sem:
            try:
                hist = await market_data_provider.get_historical_candles(
                    item["symbol"], item["exchange"], interval="1d", period="1mo", indicators=set()
                )
                bars = hist.candles
                if not bars:
                    return None
                last_b = bars[-1]
                prev_b = bars[-2] if len(bars) >= 2 else bars[-1]
                chg = round(last_b.close - prev_b.close, 4)
                chg_pct = round((chg / prev_b.close) * 100.0, 2) if prev_b.close else 0.0
                q = MarketQuoteResponse(
                    symbol=hist.symbol,
                    exchange=hist.exchange,
                    provider_symbol=hist.provider_symbol,
                    name=hist.name,
                    currency=hist.currency,
                    sector=item.get("sector"),
                    market_region=hist.exchange.value,
                    last_price=last_b.close,
                    previous_close=prev_b.close,
                    change=chg,
                    change_percent=chg_pct,
                    day_high=last_b.high,
                    day_low=last_b.low,
                    day_open=last_b.open,
                    volume=int(last_b.volume),
                    as_of_utc=hist.as_of_utc,
                    market_status=hist.market_status,
                    source=hist.source,
                    feed_type=hist.feed_type,
                    is_delayed=hist.is_delayed,
                )
                avg_vol_20 = (
                    float(np.mean([b.volume for b in bars[-21:-1]]))
                    if len(bars) >= 5
                    else float(np.mean([b.volume for b in bars]))
                )
                cur_vol = float(last_b.volume or 0.0)
                vol_ratio = round(cur_vol / avg_vol_20, 2) if avg_vol_20 > 0 else 1.0
                ret_5d = (
                    round(((last_b.close / bars[-6].close) - 1.0) * 100.0, 2)
                    if len(bars) >= 6 and bars[-6].close > 0
                    else None
                )
                ret_20d = (
                    round(((last_b.close / bars[0].close) - 1.0) * 100.0, 2)
                    if len(bars) >= 15 and bars[0].close > 0
                    else None
                )
                return item, q, vol_ratio, ret_5d, ret_20d
            except Exception:
                return None

    earnings_targets = [
        ("RELIANCE", ExchangeCode.NSE),
        ("TCS", ExchangeCode.NSE),
        ("HDFCBANK", ExchangeCode.NSE),
        ("INFY", ExchangeCode.NSE),
        ("AAPL", ExchangeCode.NASDAQ),
        ("MSFT", ExchangeCode.NASDAQ),
        ("NVDA", ExchangeCode.NASDAQ),
        ("TSLA", ExchangeCode.NASDAQ),
    ]

    async def _safe_earnings(sym: str, ex: ExchangeCode) -> Optional[EarningsEventItem]:
        async with sem:
            try:
                _, _, ev = await market_data_provider.get_fundamentals_and_financials(sym, ex)
                return ev
            except Exception:
                return None

    indices_task = asyncio.gather(*(_safe_quote(s, e) for s, e in index_targets))
    crypto_task = asyncio.gather(*(_safe_quote(s, e) for s, e in crypto_targets))
    equities_task = asyncio.gather(*(_safe_equity_snapshot(it) for it in equity_items))
    earnings_task = asyncio.gather(*(_safe_earnings(s, e) for s, e in earnings_targets))
    inst_task = _fetch_nse_institutional_feeds()

    indices_raw, crypto_raw, eq_raw, earnings_raw, (fii_block, ipo_block) = await asyncio.gather(
        indices_task, crypto_task, equities_task, earnings_task, inst_task
    )

    indices = [q for q in indices_raw if q is not None]
    crypto = [q for q in crypto_raw if q is not None]
    eq_snapshots = [row for row in eq_raw if row is not None]
    eq_quotes = [row[1] for row in eq_snapshots]

    top_gainers = sorted(eq_quotes, key=lambda q: q.change_percent, reverse=True)[:8]
    top_losers = sorted(eq_quotes, key=lambda q: q.change_percent)[:8]
    most_active = sorted(eq_quotes, key=lambda q: q.volume or 0, reverse=True)[:8]

    unusual_volume: List[UnusualVolumeItem] = []
    sector_buckets: Dict[str, List[Tuple[MarketQuoteResponse, Optional[float], Optional[float]]]] = defaultdict(list)
    heatmap: List[HeatmapTile] = []

    for item, q, vol_ratio, ret_5d, ret_20d in eq_snapshots:
        sector_name = item.get("sector") or "Other"
        sector_buckets[sector_name].append((q, ret_5d, ret_20d))
        if vol_ratio >= 1.35 and (q.volume or 0) > 0:
            avg_20 = round((q.volume or 0) / max(vol_ratio, 1e-4), 1)
            unusual_volume.append(
                UnusualVolumeItem(
                    symbol=q.symbol,
                    exchange=q.exchange,
                    name=q.name,
                    currency=q.currency,
                    last_price=q.last_price,
                    change_percent=q.change_percent,
                    volume=q.volume or 0,
                    avg_volume_20d=avg_20,
                    volume_ratio=vol_ratio,
                )
            )
        heatmap.append(
            HeatmapTile(
                symbol=q.symbol,
                exchange=q.exchange,
                name=q.name,
                sector=sector_name,
                region=q.market_region or "OTHER",
                currency=q.currency,
                last_price=q.last_price,
                change_percent=q.change_percent,
                volume=q.volume,
            )
        )

    for cq in crypto:
        heatmap.append(
            HeatmapTile(
                symbol=cq.symbol,
                exchange=cq.exchange,
                name=cq.name,
                sector="Cryptocurrency",
                region="CRYPTO",
                currency=cq.currency,
                last_price=cq.last_price,
                change_percent=cq.change_percent,
                volume=cq.volume,
            )
        )

    unusual_volume.sort(key=lambda u: u.volume_ratio, reverse=True)

    sectors: List[SectorPerformanceItem] = []
    for sec, rows in sector_buckets.items():
        quotes_only = [r[0] for r in rows]
        r5 = [r[1] for r in rows if r[1] is not None]
        r20 = [r[2] for r in rows if r[2] is not None]
        leader = max(quotes_only, key=lambda x: x.change_percent)
        sectors.append(
            SectorPerformanceItem(
                sector=sec,
                stock_count=len(quotes_only),
                avg_change_pct=round(float(np.mean([x.change_percent for x in quotes_only])), 2),
                avg_5d_return_pct=round(float(np.mean(r5)), 2) if r5 else None,
                avg_20d_return_pct=round(float(np.mean(r20)), 2) if r20 else None,
                leader_symbol=leader.symbol,
                leader_change_pct=leader.change_percent,
            )
        )
    sectors.sort(key=lambda s: s.avg_change_pct, reverse=True)

    earnings_calendar = sorted(
        [ev for ev in earnings_raw if ev is not None],
        key=lambda e: e.earnings_date,
    )

    resp = AdvancedDashboardResponse(
        as_of_utc=datetime.now(timezone.utc),
        source=market_data_provider.source_name,
        is_delayed=True,
        indices=indices,
        crypto=crypto,
        top_gainers=top_gainers,
        top_losers=top_losers,
        most_active=most_active,
        unusual_volume=unusual_volume[:10],
        sectors=sectors,
        heatmap=heatmap,
        earnings_calendar=earnings_calendar,
        ipo_centre=ipo_block,
        fii_dii_activity=fii_block,
    )
    _DASHBOARD_CACHE = (now_mono, resp)
    return resp


async def get_stock_comparison(
    symbols_param: str, period: str = "6mo"
) -> StockComparisonResponse:
    """Compare up to 4 instruments simultaneously with normalized base-100 performance."""
    raw_tokens = [tok.strip() for tok in symbols_param.split(",") if tok.strip()]
    if not raw_tokens or len(raw_tokens) > 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide between 1 and 4 comma-separated instruments (e.g. RELIANCE:NSE,TCS:NSE,AAPL:NASDAQ).",
        )

    pairs: List[Tuple[str, ExchangeCode]] = []
    for tok in raw_tokens:
        if ":" in tok:
            sym, ex_raw = tok.split(":", 1)
            try:
                ex = ExchangeCode(ex_raw.strip().upper())
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported exchange '{ex_raw}' in '{tok}'.",
                ) from exc
        else:
            sym, ex = tok, ExchangeCode.NSE
        pairs.append((clean_canonical_symbol(sym, ex), ex))

    async def _build_item(sym: str, ex: ExchangeCode) -> StockComparisonItem:
        quote, hist, (fund, _, _) = await asyncio.gather(
            market_data_provider.get_quote(sym, ex),
            market_data_provider.get_historical_candles(sym, ex, interval="1d", period=period, indicators=set()),
            market_data_provider.get_fundamentals_and_financials(sym, ex),
        )
        closes = [c.close for c in hist.candles]
        times = [c.time for c in hist.candles]
        base = closes[0] if closes and closes[0] > 0 else 1.0
        norm = [
            IndicatorPoint(time=t, value=round((c / base) * 100.0, 2))
            for t, c in zip(times, closes)
        ]
        s_closes = pd.Series(closes, dtype=float)
        rets = s_closes.pct_change().dropna()
        ret_1m = round(float(((s_closes.iloc[-1] / s_closes.iloc[max(0, len(s_closes) - 22)]) - 1.0) * 100.0), 2) if len(s_closes) > 2 else None
        ret_3m = round(float(((s_closes.iloc[-1] / s_closes.iloc[max(0, len(s_closes) - 64)]) - 1.0) * 100.0), 2) if len(s_closes) > 10 else None
        ann_vol = round(float(rets.std() * np.sqrt(252) * 100.0), 2) if len(rets) > 5 else None
        return StockComparisonItem(
            quote=quote,
            fundamentals=fund,
            normalized_series=norm,
            return_1m_pct=ret_1m,
            return_3m_pct=ret_3m,
            annualized_volatility_pct=ann_vol,
        )

    try:
        items = list(await asyncio.gather(*(_build_item(s, e) for s, e in pairs)))
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return StockComparisonResponse(period=period, items=items)


async def get_stock_detail(
    db: AsyncSession,
    symbol: str,
    exchange: ExchangeCode,
    interval: str = "1d",
    period: str = "6mo",
) -> StockDetailResponse:
    """Assemble full stock intelligence page payload (OHLCV, fundamentals, news, AI history, DNA)."""
    clean = clean_canonical_symbol(symbol, exchange)
    try:
        quote, history, (fundamentals, financials, _) = await asyncio.gather(
            market_data_provider.get_quote(clean, exchange),
            market_data_provider.get_historical_candles(clean, exchange, interval=interval, period=period),
            market_data_provider.get_fundamentals_and_financials(clean, exchange),
        )
    except MarketDataUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    news_list: List[dict] = []
    try:
        news_resp = await fetch_market_news_sentiment(
            db, symbol=clean, exchange=exchange, limit=8
        )
        news_list = [art.model_dump() for art in news_resp.articles]
    except Exception:
        news_list = []

    fc_res = await db.execute(
        select(ForecastRun)
        .where(ForecastRun.symbol == clean, ForecastRun.exchange == exchange)
        .order_by(desc(ForecastRun.created_at))
        .limit(10)
    )
    forecast_rows = [
        {
            "id": row.id,
            "model_type": row.model_type.value,
            "horizon_days": row.horizon_days,
            "metrics": row.metrics_json,
            "created_at": row.created_at.isoformat(),
        }
        for row in fc_res.scalars().all()
    ]

    try:
        dna_payload = await build_stock_dna_and_xai(clean, exchange, news_items=news_list)
        risk_summary = dna_payload["historical_behavior"]
    except Exception:
        dna_payload = None
        risk_summary = {}

    return StockDetailResponse(
        quote=quote,
        history=history,
        fundamentals=fundamentals,
        financials=financials,
        recent_news=news_list,
        forecast_history=forecast_rows,
        risk_summary=risk_summary,
        stock_dna=dna_payload,
    )
