"""Phase 9 tests: Trader Community Forums and real-time 1m/ticker-tape endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.db.models import ExchangeCode
from app.db.session import create_engine_from_url, get_db_session
from app.main import app
from app.schemas.markets import MarketQuoteResponse


@pytest.mark.asyncio
async def test_forums_crud_likes_comments_and_author_protection(tmp_path) -> None:
    """Verify creating forum threads, commenting, toggling likes, and owner-only deletion."""
    db_file = tmp_path / "phase9_forums.db"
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
        reg_a = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "forum_a@stockvision.ai",
                "full_name": "Rohan Trader",
                "password": "Password123",
            },
        )
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        reg_b = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "forum_b@stockvision.ai",
                "full_name": "Priya Analyst",
                "password": "Password123",
            },
        )
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        # User A creates a Forex thread
        create_res = await client.post(
            "/api/v1/forums/posts",
            json={
                "title": "USD/INR breakout watch above 92.80",
                "content": "Watching RBI intervention levels and 1m momentum on USDINR=X.",
                "category": "FOREX",
                "symbol": "USD/INR",
                "exchange": "FOREX",
                "sentiment_bias": "BULLISH",
            },
            headers=headers_a,
        )
        assert create_res.status_code == 201
        post = create_res.json()
        assert post["symbol"] == "USDINR"
        assert post["category"] == "FOREX"
        assert post["is_owner"] is True
        post_id = post["id"]

        # User B likes and comments
        like_res = await client.post(
            f"/api/v1/forums/posts/{post_id}/like", headers=headers_b
        )
        assert like_res.status_code == 200
        assert like_res.json()["likes_count"] == 1
        assert like_res.json()["liked_by_me"] is True

        # Toggle off
        unlike_res = await client.post(
            f"/api/v1/forums/posts/{post_id}/like", headers=headers_b
        )
        assert unlike_res.json()["likes_count"] == 0

        comment_res = await client.post(
            f"/api/v1/forums/posts/{post_id}/comments",
            json={"content": "Agree, RSI(14) looks strong on the hourly chart."},
            headers=headers_b,
        )
        assert comment_res.status_code == 200
        assert comment_res.json()["comments_count"] == 1

        # User B cannot delete User A's post
        forbid_del = await client.delete(
            f"/api/v1/forums/posts/{post_id}", headers=headers_b
        )
        assert forbid_del.status_code == 403

        # Filter by category & symbol
        list_res = await client.get(
            "/api/v1/forums/posts?category=FOREX&symbol=USDINR", headers=headers_b
        )
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1

        # User A deletes their own post
        ok_del = await client.delete(
            f"/api/v1/forums/posts/{post_id}", headers=headers_a
        )
        assert ok_del.status_code == 200

        # Verify ticker-tape endpoint works cleanly
        sample_tape = [
            MarketQuoteResponse(
                symbol="EURUSD",
                exchange=ExchangeCode.FOREX,
                provider_symbol="EURUSD=X",
                name="EUR / USD",
                currency="USD",
                last_price=1.086,
                previous_close=1.084,
                change=0.002,
                change_percent=0.18,
                as_of_utc=datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc),
                market_status="OPEN",
                source="YahooFinance",
                feed_type="REALTIME_INTRADAY",
                is_delayed=False,
            )
        ]
        with patch(
            "app.api.v1.markets.market_data_provider.get_ticker_tape",
            new=AsyncMock(return_value=sample_tape),
        ):
            tape_res = await client.get("/api/v1/markets/ticker-tape", headers=headers_a)
            assert tape_res.status_code == 200
            assert tape_res.json()[0]["feed_type"] == "REALTIME_INTRADAY"

    app.dependency_overrides.clear()
    await test_engine.dispose()
