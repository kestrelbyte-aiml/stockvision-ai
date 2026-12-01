"""Phase 7 tests: Fernet vault, broker connection isolation, and 2-step live execution."""

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.crypto import decrypt_credentials, encrypt_credentials
from app.db.base import Base
from app.db.models import BrokerConnection, ExchangeCode
from app.db.session import create_engine_from_url, get_db_session
from app.main import app
from app.schemas.markets import MarketQuoteResponse


def test_fernet_vault_roundtrip() -> None:
    """Verify broker credentials encrypt to ciphertext and decrypt accurately."""
    secret = {"api_key": "kite-key-123", "access_token": "tok-abc-999"}
    cipher = encrypt_credentials(secret)
    assert "kite-key-123" not in cipher
    assert "tok-abc-999" not in cipher
    assert decrypt_credentials(cipher) == secret


@pytest.mark.asyncio
async def test_live_broker_vault_isolation_and_two_step_confirmation(tmp_path) -> None:
    """Verify DEMO rejection, encrypted LIVE connect, 2-step confirmation, and kill switch."""
    db_file = tmp_path / "phase7_broker.db"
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
        symbol="AAPL",
        exchange=ExchangeCode.NASDAQ,
        provider_symbol="AAPL",
        name="Apple Inc.",
        currency="USD",
        last_price=200.0,
        previous_close=198.0,
        change=2.0,
        change_percent=1.01,
        as_of_utc=datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc),
        market_status="OPEN",
        source="YahooFinance",
        feed_type="DELAYED_OR_EOD",
        is_delayed=True,
    )

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "live@stockvision.ai",
                "full_name": "Live Trader",
                "password": "Password123",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        live_acc = next(
            a for a in reg.json()["accounts"] if a["account_type"] == "LIVE"
        )

        # 1. Connecting broker while DEMO is active must be rejected
        demo_reject = await client.post(
            "/api/v1/broker/connect",
            json={
                "provider": "ALPACA",
                "api_key": "PKTEST",
                "api_secret": "SKTEST",
                "use_paper_endpoint": True,
            },
            headers=headers,
        )
        assert demo_reject.status_code == 400

        # Switch to LIVE account
        await client.post(f"/api/v1/accounts/{live_acc['id']}/select", headers=headers)

        alpaca_adapter = "app.services.broker.adapters.AlpacaAdapter"
        with patch(
            f"{alpaca_adapter}.validate_and_get_balance",
            new=AsyncMock(return_value=(Decimal("50000.0000"), "USD")),
        ):
            conn_res = await client.post(
                "/api/v1/broker/connect",
                json={
                    "provider": "ALPACA",
                    "api_key": "PK_REAL_KEY",
                    "api_secret": "SK_SUPER_SECRET",
                    "use_paper_endpoint": True,
                },
                headers=headers,
            )
            assert conn_res.status_code == 200
            conn_data = conn_res.json()
            assert conn_data["status"] == "CONNECTED"
            assert conn_data["provider"] == "ALPACA"
            assert Decimal(conn_data["cash_balance"]) == Decimal("50000.0000")
            assert "SK_SUPER_SECRET" not in conn_res.text

        # Verify DB stores encrypted ciphertext, not plaintext
        async with session_factory() as check_db:
            db_conn = (
                await check_db.execute(
                    select(BrokerConnection).where(
                        BrokerConnection.account_id == live_acc["id"]
                    )
                )
            ).scalar_one()
            assert db_conn.encrypted_access_token is not None
            assert "SK_SUPER_SECRET" not in db_conn.encrypted_access_token

        # 2. Step 1 Preview (requires stop_price on LIVE because RiskRule.require_stop_loss=True)
        with patch(
            "app.services.broker.live_service.market_data_provider.get_quote",
            new=AsyncMock(return_value=sample_quote),
        ), patch(
            "app.services.broker.live_service.market_data_provider.get_fx_rate",
            new=AsyncMock(return_value=1.0),
        ):
            missing_sl = await client.post(
                "/api/v1/broker/orders/preview",
                json={
                    "symbol": "AAPL",
                    "exchange": "NASDAQ",
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": 5,
                },
                headers=headers,
            )
            assert missing_sl.status_code == 400
            assert "stop_price" in missing_sl.json()["detail"].lower()

            preview_res = await client.post(
                "/api/v1/broker/orders/preview",
                json={
                    "symbol": "AAPL",
                    "exchange": "NASDAQ",
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": 5,
                    "stop_price": 190.0,
                },
                headers=headers,
            )
            assert preview_res.status_code == 200
            conf_token = preview_res.json()["confirmation_token"]

        # 3. Step 2 without explicit confirm_real_capital fails
        no_confirm = await client.post(
            "/api/v1/broker/orders/execute",
            json={"confirmation_token": conf_token, "confirm_real_capital": False},
            headers=headers,
        )
        assert no_confirm.status_code == 400

        # 4. Step 2 with valid token and confirmation dispatches to adapter
        with patch(
            f"{alpaca_adapter}.place_order",
            new=AsyncMock(return_value="alpaca-ord-98765"),
        ):
            exec_res = await client.post(
                "/api/v1/broker/orders/execute",
                json={"confirmation_token": conf_token, "confirm_real_capital": True},
                headers=headers,
            )
            assert exec_res.status_code == 200
            assert exec_res.json()["broker_order_id"] == "alpaca-ord-98765"

        # 5. Engaging Kill Switch blocks Step 2 even with an existing preview token
        await client.put(
            "/api/v1/risk/rules",
            json={"kill_switch_active": True},
            headers=headers,
        )
        ks_blocked = await client.post(
            "/api/v1/broker/orders/execute",
            json={"confirmation_token": conf_token, "confirm_real_capital": True},
            headers=headers,
        )
        assert ks_blocked.status_code == 400
        assert "kill switch" in ks_blocked.json()["detail"].lower()

        # 6. Disconnect wipes encrypted credentials
        disc_res = await client.delete("/api/v1/broker/connection", headers=headers)
        assert disc_res.status_code == 200
        assert disc_res.json()["status"] == "DISCONNECTED"

        async with session_factory() as check_db:
            db_conn_after = (
                await check_db.execute(
                    select(BrokerConnection).where(
                        BrokerConnection.account_id == live_acc["id"]
                    )
                )
            ).scalar_one()
            assert db_conn_after.encrypted_access_token is None

    app.dependency_overrides.clear()
    await test_engine.dispose()
