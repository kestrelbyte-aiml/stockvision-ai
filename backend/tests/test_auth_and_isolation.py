"""Phase 2 tests: JWT auth, ₹10L Demo provisioning, and DEMO/LIVE isolation."""

from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.db.session import create_engine_from_url, get_db_session
from app.main import app


@pytest.fixture
async def isolated_client(tmp_path):
    """Provide an AsyncClient wired to a clean per-test SQLite database."""
    db_file = tmp_path / "phase2_auth_test.db"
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
        yield client

    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest.mark.asyncio
async def test_register_provisions_isolated_demo_and_live_accounts(
    isolated_client: AsyncClient,
) -> None:
    """Registering a user provisions a ₹10L DEMO account and disconnected LIVE slot."""
    res = await isolated_client.post(
        "/api/v1/auth/register",
        json={
            "email": "Trader@StockVision.AI",
            "full_name": "Aarav Mehta",
            "password": "StrongPassword123",
            "preferred_currency": "INR",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "trader@stockvision.ai"

    accounts = data["accounts"]
    assert len(accounts) == 2

    demo = next(a for a in accounts if a["account_type"] == "DEMO")
    live = next(a for a in accounts if a["account_type"] == "LIVE")

    assert Decimal(demo["cash_balance"]) == Decimal("1000000.0000")
    assert demo["broker_name"] == "PAPER"
    assert demo["is_selected"] is True

    assert Decimal(live["cash_balance"]) == Decimal("0.0000")
    assert live["broker_connection"]["status"] == "DISCONNECTED"
    assert live["is_selected"] is False

    # Verify opening ₹10L ledger transaction exists on DEMO and not on LIVE
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    demo_ledger = await isolated_client.get(
        f"/api/v1/accounts/{demo['id']}/ledger", headers=headers
    )
    assert demo_ledger.status_code == 200
    entries = demo_ledger.json()
    assert len(entries) == 1
    assert entries[0]["entry_type"] == "INITIAL_VIRTUAL_CREDIT"
    assert Decimal(entries[0]["amount"]) == Decimal("1000000.0000")

    live_ledger = await isolated_client.get(
        f"/api/v1/accounts/{live['id']}/ledger", headers=headers
    )
    assert live_ledger.status_code == 200
    assert live_ledger.json() == []


@pytest.mark.asyncio
async def test_login_account_switching_and_cross_user_isolation(
    isolated_client: AsyncClient,
) -> None:
    """Verify login errors, mode switching, and strict user-to-user isolation."""
    reg_a = await isolated_client.post(
        "/api/v1/auth/register",
        json={
            "email": "usera@stockvision.ai",
            "full_name": "User Alpha",
            "password": "PasswordAlpha1",
        },
    )
    assert reg_a.status_code == 201
    accounts_a = reg_a.json()["accounts"]
    demo_a = next(a for a in accounts_a if a["account_type"] == "DEMO")
    live_a = next(a for a in accounts_a if a["account_type"] == "LIVE")

    # Duplicate registration blocked
    dup_res = await isolated_client.post(
        "/api/v1/auth/register",
        json={
            "email": "usera@stockvision.ai",
            "full_name": "Duplicate",
            "password": "PasswordAlpha1",
        },
    )
    assert dup_res.status_code == 409

    # Wrong password rejected
    bad_login = await isolated_client.post(
        "/api/v1/auth/login",
        json={"email": "usera@stockvision.ai", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = await isolated_client.post(
        "/api/v1/auth/login",
        json={"email": "usera@stockvision.ai", "password": "PasswordAlpha1"},
    )
    assert good_login.status_code == 200
    headers_a = {"Authorization": f"Bearer {good_login.json()['access_token']}"}

    # Switch User A from DEMO -> LIVE -> DEMO
    switch_live = await isolated_client.post(
        f"/api/v1/accounts/{live_a['id']}/select", headers=headers_a
    )
    assert switch_live.status_code == 200
    assert switch_live.json()["active_account"]["account_type"] == "LIVE"

    active_now = await isolated_client.get("/api/v1/accounts/active", headers=headers_a)
    assert active_now.status_code == 200
    assert active_now.json()["id"] == live_a["id"]

    # Register User B and ensure User B cannot access or switch to User A's accounts
    reg_b = await isolated_client.post(
        "/api/v1/auth/register",
        json={
            "email": "userb@stockvision.ai",
            "full_name": "User Beta",
            "password": "PasswordBeta1",
        },
    )
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    forbidden_ledger = await isolated_client.get(
        f"/api/v1/accounts/{demo_a['id']}/ledger", headers=headers_b
    )
    assert forbidden_ledger.status_code == 404

    forbidden_switch = await isolated_client.post(
        f"/api/v1/accounts/{demo_a['id']}/select", headers=headers_b
    )
    assert forbidden_switch.status_code == 404

    unauth_res = await isolated_client.get("/api/v1/accounts")
    assert unauth_res.status_code == 401
