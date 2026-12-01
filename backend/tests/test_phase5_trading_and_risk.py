"""Phase 5 tests: Paper trading engine, portfolio P&L, risk limits, and isolation."""

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.db.models import ExchangeCode
from app.db.session import create_engine_from_url, get_db_session
from app.main import app
from app.schemas.markets import MarketQuoteResponse


def _quote(symbol: str, price: float, exchange: ExchangeCode = ExchangeCode.NSE) -> MarketQuoteResponse:
    return MarketQuoteResponse(
        symbol=symbol,
        exchange=exchange,
        provider_symbol=f"{symbol}.NS" if exchange == ExchangeCode.NSE else symbol,
        name=symbol,
        currency="INR" if exchange == ExchangeCode.NSE else "USD",
        last_price=price,
        previous_close=price,
        change=0.0,
        change_percent=0.0,
        as_of_utc=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
        market_status="CLOSED",
        source="YahooFinance",
        feed_type="DELAYED_OR_EOD",
        is_delayed=True,
    )


@pytest.mark.asyncio
async def test_paper_buy_sell_portfolio_and_demo_reset(tmp_path) -> None:
    """Verify Market BUY/SELL accounting, P&L calculation, trade log, and demo reset."""
    db_file = tmp_path / "phase5_trading.db"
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
                "email": "paper@stockvision.ai",
                "full_name": "Paper Trader",
                "password": "Password123",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        demo_acc = next(
            a for a in reg.json()["accounts"] if a["account_type"] == "DEMO"
        )

        # 1. BUY 100 RELIANCE @ ₹1000.00 (notional ₹1,00,000 + ₹30 fee)
        with patch(
            "app.services.trading.paper_engine.market_data_provider.get_quote",
            new=AsyncMock(return_value=_quote("RELIANCE", 1000.0)),
        ), patch(
            "app.services.trading.paper_engine.market_data_provider.get_fx_rate",
            new=AsyncMock(return_value=1.0),
        ):
            buy_res = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "RELIANCE",
                    "exchange": "NSE",
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": 100,
                },
                headers=headers,
            )
            assert buy_res.status_code == 200
            buy_data = buy_res.json()
            assert buy_data["order"]["status"] == "FILLED"
            assert Decimal(buy_data["trade"]["fees"]) == Decimal("30.0000")
            assert Decimal(buy_data["cash_balance_after"]) == Decimal("899970.0000")

        # 2. Portfolio valuation when RELIANCE rises to ₹1100 (+₹10,000 unrealized)
        with patch(
            "app.services.trading.paper_engine.market_data_provider.get_quote",
            new=AsyncMock(return_value=_quote("RELIANCE", 1100.0)),
        ), patch(
            "app.services.trading.paper_engine.market_data_provider.get_fx_rate",
            new=AsyncMock(return_value=1.0),
        ):
            port_res = await client.get("/api/v1/trading/portfolio", headers=headers)
            assert port_res.status_code == 200
            port = port_res.json()
            assert Decimal(port["holdings_market_value"]) == Decimal("110000.0000")
            assert Decimal(port["total_unrealized_pnl"]) == Decimal("10000.0000")

            # 3. SELL 40 shares @ ₹1100 -> realized P&L = (100*40) - fee(13.20) = 3986.80
            sell_res = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "RELIANCE",
                    "exchange": "NSE",
                    "side": "SELL",
                    "order_type": "MARKET",
                    "quantity": 40,
                },
                headers=headers,
            )
            assert sell_res.status_code == 200
            assert Decimal(sell_res.json()["trade"]["fees"]) == Decimal("13.2000")

        port_after_sell = await client.get("/api/v1/trading/portfolio", headers=headers)
        assert Decimal(port_after_sell.json()["total_realized_pnl"]) == Decimal("3986.8000")

        trades_res = await client.get("/api/v1/trading/trades", headers=headers)
        assert trades_res.status_code == 200
        assert len(trades_res.json()) == 2

        # 4. Reset demo back to ₹10,00,000
        reset_res = await client.post("/api/v1/trading/demo/reset", headers=headers)
        assert reset_res.status_code == 200
        assert Decimal(reset_res.json()["cash_balance"]) == Decimal("1000000.0000")

        ledger_res = await client.get(
            f"/api/v1/accounts/{demo_acc['id']}/ledger", headers=headers
        )
        assert any(e["entry_type"] == "DEMO_RESET" for e in ledger_res.json())

    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest.mark.asyncio
async def test_limit_orders_risk_rules_and_live_isolation(tmp_path) -> None:
    """Verify pending limit execution, risk guardrails, and LIVE execution block."""
    db_file = tmp_path / "phase5_risk_isolation.db"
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
                "email": "risk@stockvision.ai",
                "full_name": "Risk Guard",
                "password": "Password123",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        live_acc = next(
            a for a in reg.json()["accounts"] if a["account_type"] == "LIVE"
        )
        demo_acc = next(
            a for a in reg.json()["accounts"] if a["account_type"] == "DEMO"
        )

        # 1. BUY LIMIT below market stays PENDING, then fills on /evaluate when price drops
        with patch(
            "app.services.trading.paper_engine.market_data_provider.get_quote",
            new=AsyncMock(return_value=_quote("TCS", 4000.0)),
        ), patch(
            "app.services.trading.paper_engine.market_data_provider.get_fx_rate",
            new=AsyncMock(return_value=1.0),
        ):
            lim_res = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "TCS",
                    "exchange": "NSE",
                    "side": "BUY",
                    "order_type": "LIMIT",
                    "quantity": 10,
                    "limit_price": 3900.0,
                },
                headers=headers,
            )
            assert lim_res.status_code == 200
            assert lim_res.json()["order"]["status"] == "PENDING"

            # Exceeding max_position_pct (25% of ₹10L = ₹2.5L) is blocked
            oversized = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "TCS",
                    "exchange": "NSE",
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": 100,
                },
                headers=headers,
            )
            assert oversized.status_code == 400
            assert "max position concentration" in oversized.json()["detail"].lower()

            # Naked short selling blocked
            short_sell = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "TCS",
                    "exchange": "NSE",
                    "side": "SELL",
                    "order_type": "MARKET",
                    "quantity": 5,
                },
                headers=headers,
            )
            assert short_sell.status_code == 400

        # Price drops to ₹3880 -> pending limit order executes
        with patch(
            "app.services.trading.paper_engine.market_data_provider.get_quote",
            new=AsyncMock(return_value=_quote("TCS", 3880.0)),
        ), patch(
            "app.services.trading.paper_engine.market_data_provider.get_fx_rate",
            new=AsyncMock(return_value=1.0),
        ):
            eval_res = await client.post("/api/v1/trading/orders/evaluate", headers=headers)
            assert eval_res.status_code == 200
            assert len(eval_res.json()) == 1
            assert eval_res.json()[0]["status"] == "FILLED"

        # 2. Kill switch blocks orders
        ks_on = await client.put(
            "/api/v1/risk/rules",
            json={"kill_switch_active": True},
            headers=headers,
        )
        assert ks_on.status_code == 200
        assert ks_on.json()["kill_switch_active"] is True

        with patch(
            "app.services.trading.paper_engine.market_data_provider.get_quote",
            new=AsyncMock(return_value=_quote("TCS", 3880.0)),
        ), patch(
            "app.services.trading.paper_engine.market_data_provider.get_fx_rate",
            new=AsyncMock(return_value=1.0),
        ):
            blocked = await client.post(
                "/api/v1/trading/orders",
                json={
                    "symbol": "TCS",
                    "exchange": "NSE",
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": 1,
                },
                headers=headers,
            )
            assert blocked.status_code == 400
            assert "kill switch" in blocked.json()["detail"].lower()

        # 3. Switching to LIVE blocks paper orders and blocks demo reset
        await client.post(f"/api/v1/accounts/{live_acc['id']}/select", headers=headers)
        live_block = await client.post(
            "/api/v1/trading/orders",
            json={
                "symbol": "TCS",
                "exchange": "NSE",
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": 1,
            },
            headers=headers,
        )
        assert live_block.status_code == 400
        assert "live broker" in live_block.json()["detail"].lower()

        live_reset_block = await client.post("/api/v1/trading/demo/reset", headers=headers)
        assert live_reset_block.status_code == 400

        # Switch back cleanly
        await client.post(f"/api/v1/accounts/{demo_acc['id']}/select", headers=headers)

    app.dependency_overrides.clear()
    await test_engine.dispose()
