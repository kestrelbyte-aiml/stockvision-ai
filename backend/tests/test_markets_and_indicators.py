"""Phase 3 tests: catalog search, technical indicators, and market API routes."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.db.models import ExchangeCode
from app.db.session import create_engine_from_url, get_db_session
from app.main import app
from app.schemas.markets import (
    CandleBar,
    HistoricalMarketResponse,
    IndicatorBundle,
    MarketQuoteResponse,
)
from app.services.market_data.catalog import (
    get_market_status,
    search_instruments,
    to_provider_symbol,
)
from app.services.market_data.indicators import compute_indicators
from app.services.market_data.provider import MarketDataUnavailableError


def test_catalog_mapping_and_market_hours() -> None:
    """Verify NSE/BSE/US symbol normalization and timezone-aware market status."""
    assert to_provider_symbol("reliance", ExchangeCode.NSE) == "RELIANCE.NS"
    assert to_provider_symbol("tcs.ns", ExchangeCode.BSE) == "TCS.BO"
    assert to_provider_symbol("aapl", ExchangeCode.NASDAQ) == "AAPL"
    assert to_provider_symbol("eur/usd", ExchangeCode.FOREX) == "EURUSD=X"
    assert to_provider_symbol("usdinr=x", ExchangeCode.FOREX) == "USDINR=X"

    india_hits = search_instruments("RELIANCE", ExchangeCode.NSE)
    assert any(item.provider_symbol == "RELIANCE.NS" for item in india_hits)

    us_hits = search_instruments("NVIDIA")
    assert any(item.symbol == "NVDA" and item.exchange == ExchangeCode.NASDAQ for item in us_hits)

    fx_hits = search_instruments("USD", ExchangeCode.FOREX)
    assert any(item.symbol == "USDINR" and item.provider_symbol == "USDINR=X" for item in fx_hits)
    assert any(item.symbol == "EURUSD" and item.currency == "USD" for item in fx_hits)

    # Monday 10:00 IST == 04:30 UTC -> NSE OPEN
    nse_open_utc = datetime(2026, 11, 30, 4, 30, tzinfo=timezone.utc)
    assert get_market_status(ExchangeCode.NSE, nse_open_utc) == "OPEN"
    assert get_market_status(ExchangeCode.FOREX, nse_open_utc) == "OPEN"

    # Monday 10:00 EST == 15:00 UTC -> NASDAQ OPEN
    us_open_utc = datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc)
    assert get_market_status(ExchangeCode.NASDAQ, us_open_utc) == "OPEN"

    # Sunday -> CLOSED
    sunday_utc = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    assert get_market_status(ExchangeCode.NSE, sunday_utc) == "CLOSED"
    assert get_market_status(ExchangeCode.NYSE, sunday_utc) == "CLOSED"


def test_technical_indicators_deterministic_math() -> None:
    """Verify SMA, EMA, RSI, MACD, Bollinger, ATR, and VWAP calculations."""
    # Pure mathematical unit-test fixture (monotonic rising series)
    bars = 35
    base_ts = 1_700_000_000
    rows = []
    for i in range(bars):
        price = 100.0 + float(i)
        rows.append(
            {
                "time": base_ts + i * 86400,
                "Open": price - 0.5,
                "High": price + 1.0,
                "Low": price - 1.0,
                "Close": price,
                "Volume": 1000.0 + i * 10.0,
            }
        )
    df = pd.DataFrame(rows)
    bundle = compute_indicators(df)

    assert len(bundle.sma20) == bars
    assert bundle.sma20[0].value is None
    # Mean of 100..119 is 109.5
    assert bundle.sma20[19].value == pytest.approx(109.5, rel=1e-4)

    # Pure uptrend with zero negative deltas yields RSI near 100
    assert bundle.rsi14[-1].value == pytest.approx(100.0, rel=1e-4)
    assert bundle.macd[-1].macd is not None
    assert bundle.bollinger[-1].upper > bundle.bollinger[-1].middle > bundle.bollinger[-1].lower
    assert bundle.atr14[-1].value == pytest.approx(2.0, rel=1e-4)
    assert bundle.vwap[-1].value is not None


@pytest.mark.asyncio
async def test_market_routes_and_unavailable_handling(tmp_path) -> None:
    """Verify authenticated market search, quote/history responses, and 503 on outage."""
    db_file = tmp_path / "phase3_markets_test.db"
    test_engine = create_engine_from_url(f"sqlite+aiosqlite:///{db_file}")

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_get_db
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "charts@stockvision.ai",
                "full_name": "Chart Tester",
                "password": "ChartPassword1",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        search_res = await client.get(
            "/api/v1/markets/search?q=TCS&exchange=NSE", headers=headers
        )
        assert search_res.status_code == 200
        assert search_res.json()[0]["provider_symbol"] == "TCS.NS"

        sample_quote = MarketQuoteResponse(
            symbol="RELIANCE",
            exchange=ExchangeCode.NSE,
            provider_symbol="RELIANCE.NS",
            name="Reliance Industries Ltd",
            currency="INR",
            last_price=1305.5,
            previous_close=1295.0,
            change=10.5,
            change_percent=0.81,
            day_high=1312.0,
            day_low=1292.0,
            day_open=1296.0,
            volume=4500000,
            as_of_utc=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
            market_status="CLOSED",
            source="YahooFinance",
            feed_type="DELAYED_OR_EOD",
            is_delayed=True,
        )

        with patch(
            "app.api.v1.markets.market_data_provider.get_quote",
            new=AsyncMock(return_value=sample_quote),
        ):
            quote_res = await client.get(
                "/api/v1/markets/quote?symbol=RELIANCE&exchange=NSE", headers=headers
            )
            assert quote_res.status_code == 200
            assert quote_res.json()["source"] == "YahooFinance"
            assert quote_res.json()["is_delayed"] is True

        sample_history = HistoricalMarketResponse(
            symbol="AAPL",
            exchange=ExchangeCode.NASDAQ,
            provider_symbol="AAPL",
            name="Apple Inc.",
            currency="USD",
            interval="1d",
            period="1mo",
            market_status="OPEN",
            source="YahooFinance",
            feed_type="DELAYED_OR_EOD",
            is_delayed=True,
            as_of_utc=datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc),
            candles=[
                CandleBar(
                    time=1_700_000_000,
                    open=180.0,
                    high=182.0,
                    low=179.5,
                    close=181.2,
                    volume=1000000.0,
                )
            ],
            indicators=IndicatorBundle(),
        )

        with patch(
            "app.api.v1.markets.market_data_provider.get_historical_candles",
            new=AsyncMock(return_value=sample_history),
        ):
            hist_res = await client.get(
                "/api/v1/markets/history?symbol=AAPL&exchange=NASDAQ&interval=1d&period=1mo",
                headers=headers,
            )
            assert hist_res.status_code == 200
            assert len(hist_res.json()["candles"]) == 1

        # Verify Rule 10: upstream outage returns 503 instead of fake data
        with patch(
            "app.api.v1.markets.market_data_provider.get_quote",
            new=AsyncMock(side_effect=MarketDataUnavailableError("Upstream offline")),
        ):
            err_res = await client.get(
                "/api/v1/markets/quote?symbol=RELIANCE&exchange=NSE", headers=headers
            )
            assert err_res.status_code == 503

    app.dependency_overrides.clear()
    await test_engine.dispose()
