"""Phase 4 tests: watchlists, multi-market screener, and NLP news sentiment."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.db.models import ExchangeCode, SentimentLabel
from app.db.session import create_engine_from_url, get_db_session
from app.main import app
from app.schemas.markets import (
    CandleBar,
    HistoricalMarketResponse,
    IndicatorBundle,
    IndicatorPoint,
    MacdPoint,
    MarketQuoteResponse,
)
from app.services.news.news_service import (
    NewsFeedUnavailableError,
    score_headline_sentiment,
)


def test_finance_sentiment_scoring() -> None:
    """Verify VADER + finance lexicon correctly classifies bullish vs bearish news."""
    bull_label, bull_score = score_headline_sentiment(
        "Reliance Industries shares rally 4% as quarterly profits beat estimates"
    )
    assert bull_label == SentimentLabel.BULLISH
    assert bull_score >= 0.15

    bear_label, bear_score = score_headline_sentiment(
        "Stock plunges after earnings miss and major analyst downgrade"
    )
    assert bear_label == SentimentLabel.BEARISH
    assert bear_score <= -0.15


@pytest.mark.asyncio
async def test_watchlist_crud_and_user_isolation(tmp_path) -> None:
    """Verify watchlist auto-provisioning, add/remove items, and cross-user isolation."""
    db_file = tmp_path / "phase4_watchlists.db"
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

    sample_quote = MarketQuoteResponse(
        symbol="TCS",
        exchange=ExchangeCode.NSE,
        provider_symbol="TCS.NS",
        name="Tata Consultancy Services Ltd",
        currency="INR",
        last_price=4120.0,
        previous_close=4090.0,
        change=30.0,
        change_percent=0.73,
        as_of_utc=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
        market_status="CLOSED",
        source="YahooFinance",
        feed_type="DELAYED_OR_EOD",
        is_delayed=True,
    )

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reg_a = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "wl_a@stockvision.ai",
                "full_name": "WL User A",
                "password": "Password123",
            },
        )
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        # Default Core Watchlist auto-created
        wl_res = await client.get("/api/v1/watchlists?include_quotes=false", headers=headers_a)
        assert wl_res.status_code == 200
        assert len(wl_res.json()) == 1
        core_id = wl_res.json()[0]["id"]

        with patch(
            "app.services.watchlist_service.market_data_provider.get_quote",
            new=AsyncMock(return_value=sample_quote),
        ):
            add_res = await client.post(
                f"/api/v1/watchlists/{core_id}/items",
                json={"symbol": "TCS", "exchange": "NSE"},
                headers=headers_a,
            )
            assert add_res.status_code == 200
            items = add_res.json()["items"]
            assert len(items) == 1
            assert items[0]["symbol"] == "TCS"
            assert items[0]["quote"]["last_price"] == 4120.0
            item_id = items[0]["id"]

            # Duplicate item returns 409
            dup_res = await client.post(
                f"/api/v1/watchlists/{core_id}/items",
                json={"symbol": "TCS", "exchange": "NSE"},
                headers=headers_a,
            )
            assert dup_res.status_code == 409

            # User B cannot add to or delete from User A's watchlist
            reg_b = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "wl_b@stockvision.ai",
                    "full_name": "WL User B",
                    "password": "Password123",
                },
            )
            headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
            forbid_res = await client.delete(
                f"/api/v1/watchlists/{core_id}/items/{item_id}", headers=headers_b
            )
            assert forbid_res.status_code == 404

            # User A deletes item cleanly
            del_res = await client.delete(
                f"/api/v1/watchlists/{core_id}/items/{item_id}", headers=headers_a
            )
            assert del_res.status_code == 200
            assert del_res.json()["items"] == []

    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest.mark.asyncio
async def test_screener_filters_and_news_outage_handling(tmp_path) -> None:
    """Verify technical screener filtering and honest 503 when news RSS is unavailable."""
    db_file = tmp_path / "phase4_screener_news.db"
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

    async def fake_hist(symbol: str, exchange: ExchangeCode, **_kwargs):
        bullish = symbol in {"RELIANCE", "NVDA"}
        close_now = 150.0 if bullish else 90.0
        rsi_val = 64.0 if bullish else 28.0
        sma20_val = 140.0 if bullish else 95.0
        sma50_val = 130.0 if bullish else 100.0
        return HistoricalMarketResponse(
            symbol=symbol,
            exchange=exchange,
            provider_symbol=symbol,
            name=symbol,
            currency="INR" if exchange == ExchangeCode.NSE else "USD",
            interval="1d",
            period="3mo",
            market_status="CLOSED",
            source="YahooFinance",
            feed_type="DELAYED_OR_EOD",
            is_delayed=True,
            as_of_utc=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
            candles=[
                CandleBar(time=1_700_000_000, open=100, high=102, low=99, close=100.0, volume=1000),
                CandleBar(time=1_700_086_400, open=100, high=close_now + 1, low=98, close=close_now, volume=2000),
            ],
            indicators=IndicatorBundle(
                rsi14=[IndicatorPoint(time=1_700_086_400, value=rsi_val)],
                sma20=[IndicatorPoint(time=1_700_086_400, value=sma20_val)],
                sma50=[IndicatorPoint(time=1_700_086_400, value=sma50_val)],
                macd=[MacdPoint(time=1_700_086_400, macd=1.2, signal=0.8, histogram=0.4 if bullish else -0.3)],
            ),
        )

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "screen@stockvision.ai",
                "full_name": "Screener Tester",
                "password": "Password123",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        with patch(
            "app.services.screener.screener_service.market_data_provider.get_historical_candles",
            side_effect=fake_hist,
        ):
            res = await client.get(
                "/api/v1/screener?trend=GOLDEN_CROSS&min_rsi=50", headers=headers
            )
            assert res.status_code == 200
            matched_symbols = {item["symbol"] for item in res.json()["items"]}
            assert matched_symbols == {"RELIANCE", "NVDA"}

        with patch(
            "app.api.v1.news.fetch_market_news_sentiment",
            new=AsyncMock(side_effect=NewsFeedUnavailableError("RSS offline")),
        ):
            news_err = await client.get("/api/v1/news?symbol=AAPL", headers=headers)
            assert news_err.status_code == 503

    app.dependency_overrides.clear()
    await test_engine.dispose()
