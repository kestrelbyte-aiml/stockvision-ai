"""Phase 8 end-to-end platform journey, production config guards, and latency headers."""

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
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


def test_production_config_guards_and_supabase_url_normalization(monkeypatch) -> None:
    """Verify PostgreSQL/Supabase URL normalization, CORS parsing, and production secret checks."""
    monkeypatch.setenv("CORS_ORIGINS", "https://frontend-rho-cyan-79.vercel.app,https://example.com")
    s_cors = Settings(_env_file=None)
    assert s_cors.cors_origins == [
        "https://frontend-rho-cyan-79.vercel.app",
        "https://example.com",
    ]
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    s1 = Settings(database_url="postgres://user:pass@db.supabase.co:5432/postgres")
    assert s1.database_url.startswith("postgresql+asyncpg://")
    assert s1.database_backend == "postgresql"

    s2 = Settings(database_url="postgresql://user:pass@localhost:5432/stockvision")
    assert s2.database_url.startswith("postgresql+asyncpg://")

    prod_bad = Settings(app_env="production")
    with pytest.raises(RuntimeError):
        prod_bad.validate_production_readiness()

    prod_good = Settings(
        app_env="production",
        jwt_secret_key="a-very-strong-production-secret-key-over-32-chars",
        encryption_key="my-production-vault-passphrase",
    )
    prod_good.validate_production_readiness()


@pytest.mark.asyncio
async def test_full_end_to_end_user_journey(tmp_path) -> None:
    """Verify complete flow: auth -> watchlist -> paper trade -> AI -> live isolation."""
    db_file = tmp_path / "phase8_e2e.db"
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

    quote_reliance = MarketQuoteResponse(
        symbol="RELIANCE",
        exchange=ExchangeCode.NSE,
        provider_symbol="RELIANCE.NS",
        name="Reliance Industries Ltd",
        currency="INR",
        last_price=1400.0,
        previous_close=1380.0,
        change=20.0,
        change_percent=1.45,
        as_of_utc=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
        market_status="CLOSED",
        source="YahooFinance",
        feed_type="DELAYED_OR_EOD",
        is_delayed=True,
    )

    candles = []
    p = 1200.0
    for i in range(150):
        np_val = p * float(np.exp(0.001 + 0.004 * np.sin(i / 5.0)))
        candles.append(
            CandleBar(
                time=1_700_000_000 + i * 86400,
                open=round(p, 2),
                high=round(max(p, np_val) * 1.004, 2),
                low=round(min(p, np_val) * 0.996, 2),
                close=round(np_val, 2),
                volume=150000.0,
            )
        )
        p = np_val

    hist_reliance = HistoricalMarketResponse(
        symbol="RELIANCE",
        exchange=ExchangeCode.NSE,
        provider_symbol="RELIANCE.NS",
        name="Reliance Industries Ltd",
        currency="INR",
        interval="1d",
        period="2y",
        market_status="CLOSED",
        source="YahooFinance",
        feed_type="DELAYED_OR_EOD",
        is_delayed=True,
        as_of_utc=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
        candles=candles,
        indicators=IndicatorBundle(),
    )

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. System info & latency header
        sys_res = await client.get("/api/v1/system/info")
        assert sys_res.status_code == 200
        assert "X-Process-Time-Ms" in sys_res.headers
        assert all(ph["status"] == "completed" for ph in sys_res.json()["phases"])

        # 2. Register user -> ₹10L Demo + Disconnected Live
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "e2e@stockvision.ai",
                "full_name": "E2E Architect",
                "password": "StrongPassword123",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        live_acc = next(
            a for a in reg.json()["accounts"] if a["account_type"] == "LIVE"
        )

        # 3. Search market & add to default watchlist
        search_res = await client.get(
            "/api/v1/markets/search?q=RELIANCE&exchange=NSE", headers=headers
        )
        assert search_res.status_code == 200
        assert search_res.json()[0]["provider_symbol"] == "RELIANCE.NS"

        wl_res = await client.get("/api/v1/watchlists?include_quotes=false", headers=headers)
        wl_id = wl_res.json()[0]["id"]

        with patch(
            "app.services.watchlist_service.market_data_provider.get_quote",
            new=AsyncMock(return_value=quote_reliance),
        ), patch(
            "app.services.trading.paper_engine.market_data_provider.get_quote",
            new=AsyncMock(return_value=quote_reliance),
        ), patch(
            "app.services.trading.paper_engine.market_data_provider.get_fx_rate",
            new=AsyncMock(return_value=1.0),
        ), patch(
            "app.services.forecasting.forecaster.market_data_provider.get_historical_candles",
            new=AsyncMock(return_value=hist_reliance),
        ):
            add_wl = await client.post(
                f"/api/v1/watchlists/{wl_id}/items",
                json={"symbol": "RELIANCE", "exchange": "NSE"},
                headers=headers,
            )
            assert add_wl.status_code == 200
            assert len(add_wl.json()["items"]) == 1

            # 4. Paper BUY 10 shares
            buy_res = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "RELIANCE",
                    "exchange": "NSE",
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": 10,
                },
                headers=headers,
            )
            assert buy_res.status_code == 200
            assert buy_res.json()["order"]["status"] == "FILLED"

            # 5. AI Forecast (XGBoost)
            ai_res = await client.post(
                "/api/v1/ai/forecast",
                json={
                    "symbol": "RELIANCE",
                    "exchange": "NSE",
                    "model_selection": "XGBOOST",
                    "horizon_days": 5,
                },
                headers=headers,
            )
            assert ai_res.status_code == 200
            assert len(ai_res.json()["models"][0]["predictions"]) == 5

            # 6. Portfolio reflects holding, then SELL all 10 shares
            port_res = await client.get("/api/v1/trading/portfolio", headers=headers)
            assert port_res.json()["open_positions_count"] == 1

            sell_res = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "RELIANCE",
                    "exchange": "NSE",
                    "side": "SELL",
                    "order_type": "MARKET",
                    "quantity": 10,
                },
                headers=headers,
            )
            assert sell_res.status_code == 200

        # 7. Switch to LIVE -> paper orders blocked, broker status shows DISCONNECTED
        await client.post(f"/api/v1/accounts/{live_acc['id']}/select", headers=headers)
        paper_blocked = await client.post(
            "/api/v1/trading/orders",
            json={
                "symbol": "RELIANCE",
                "exchange": "NSE",
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": 1,
            },
            headers=headers,
        )
        assert paper_blocked.status_code == 400

        broker_st = await client.get("/api/v1/broker/status", headers=headers)
        assert broker_st.status_code == 200
        assert broker_st.json()["status"] == "DISCONNECTED"
        assert Decimal(broker_st.json()["cash_balance"]) == Decimal("0.0000")

    app.dependency_overrides.clear()
    await test_engine.dispose()
