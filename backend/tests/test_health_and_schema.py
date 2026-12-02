"""Phase 1 tests: API health, system info, and database schema verification."""

from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect

from app.db.base import Base
from app.db.models import AccountType, TradingAccount, User
from app.db.session import create_engine_from_url
from app.main import app


@pytest.mark.asyncio
async def test_root_and_health_endpoints() -> None:
    """Verify root, /api/v1/health, and /api/v1/system/info respond cleanly."""
    # Ensure lifespan tables exist on the default engine
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            root_res = await client.get("/")
            assert root_res.status_code == 200
            assert root_res.json()["service"] == "STOCKVISION AI"

            health_res = await client.get("/api/v1/health")
            assert health_res.status_code == 200
            health_data = health_res.json()
            assert health_data["status"] == "ok"
            assert health_data["database_connected"] is True

            info_res = await client.get("/api/v1/system/info")
            assert info_res.status_code == 200
            info_data = info_res.json()
            assert info_data["current_phase"] == 8
            assert set(info_data["supported_markets"]) == {"NSE", "BSE", "NASDAQ", "NYSE", "FOREX"}
            assert set(info_data["planned_models"]) == {"LSTM", "RANDOM_FOREST", "XGBOOST"}


@pytest.mark.asyncio
async def test_schema_tables_and_account_isolation(tmp_path) -> None:
    """Verify all core tables are created and Demo accounts default to ₹10,00,000."""
    db_file = tmp_path / "schema_test.db"
    test_engine = create_engine_from_url(f"sqlite+aiosqlite:///{db_file}")

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        table_names = await conn.run_sync(lambda sync_conn: set(inspect(sync_conn).get_table_names()))

    expected_tables = {
        "users",
        "trading_accounts",
        "broker_connections",
        "instruments",
        "watchlists",
        "watchlist_items",
        "orders",
        "trades",
        "positions",
        "ledger_transactions",
        "risk_rules",
        "forecast_runs",
        "news_sentiment",
    }
    assert expected_tables.issubset(table_names)

    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        user = User(
            email="architect@stockvision.ai",
            full_name="Test Architect",
            hashed_password="placeholder-hash-phase1",
        )
        session.add(user)
        await session.flush()

        demo_acc = TradingAccount(
            user_id=user.id,
            account_type=AccountType.DEMO,
            label="Virtual Paper Account",
            broker_name="PAPER",
        )
        session.add(demo_acc)
        await session.commit()
        await session.refresh(demo_acc)

        assert demo_acc.account_type == AccountType.DEMO
        assert demo_acc.cash_balance == Decimal("1000000.0000")
        assert demo_acc.currency == "INR"

    await test_engine.dispose()
