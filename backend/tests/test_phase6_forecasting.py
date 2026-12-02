"""Phase 6 tests: feature pipeline and Random Forest, XGBoost, LSTM forecasting."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.db.models import ExchangeCode
from app.db.session import create_engine_from_url, get_db_session
from app.main import app
from app.schemas.markets import CandleBar, HistoricalMarketResponse, IndicatorBundle
from app.services.market_data.provider import MarketDataUnavailableError


def _make_deterministic_candles(count: int = 200) -> list[CandleBar]:
    """Build deterministic mathematical fixture series strictly for ML unit testing."""
    base_ts = 1_700_000_000
    candles: list[CandleBar] = []
    price = 1000.0
    for i in range(count):
        drift = 0.0012 + 0.006 * np.sin(i / 6.0)
        next_price = price * float(np.exp(drift))
        candles.append(
            CandleBar(
                time=base_ts + i * 86400,
                open=round(price, 4),
                high=round(max(price, next_price) * 1.005, 4),
                low=round(min(price, next_price) * 0.995, 4),
                close=round(next_price, 4),
                volume=100000.0 + float((i % 10) * 5000),
            )
        )
        price = next_price
    return candles


@pytest.mark.asyncio
async def test_forecast_all_three_models_and_persistence(tmp_path) -> None:
    """Verify RF, XGBoost, and LSTM forecast execution, metrics, bands, and DB storage."""
    db_file = tmp_path / "phase6_ai.db"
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

    candles = _make_deterministic_candles(200)
    sample_hist = HistoricalMarketResponse(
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
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "ai@stockvision.ai",
                "full_name": "ML Researcher",
                "password": "Password123",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        with patch(
            "app.services.forecasting.forecaster.market_data_provider.get_historical_candles",
            new=AsyncMock(return_value=sample_hist),
        ):
            res = await client.post(
                "/api/v1/ai/forecast",
                json={
                    "symbol": "RELIANCE",
                    "exchange": "NSE",
                    "model_selection": "ALL",
                    "horizon_days": 5,
                },
                headers=headers,
            )
            assert res.status_code == 200
            data = res.json()
            assert data["symbol"] == "RELIANCE"
            assert len(data["models"]) == 4

            model_types = {m["model_type"] for m in data["models"]}
            assert model_types == {"RANDOM_FOREST", "XGBOOST", "ARIMA", "LSTM"}

            for model_res in data["models"]:
                assert len(model_res["predictions"]) == 5
                assert model_res["metrics"]["rmse"] >= 0
                assert model_res["metrics"]["train_samples"] > 0
                assert model_res["metrics"]["test_samples"] > 0
                for pt in model_res["predictions"]:
                    assert pt["lower_bound"] <= pt["predicted_price"] <= pt["upper_bound"]
                if model_res["model_type"] in ("RANDOM_FOREST", "XGBOOST"):
                    assert len(model_res["feature_importances"]) > 0

        # Verify persisted history
        hist_res = await client.get(
            "/api/v1/ai/history?symbol=RELIANCE&exchange=NSE", headers=headers
        )
        assert hist_res.status_code == 200
        assert len(hist_res.json()) == 4

        # Verify 503 when upstream market data is unavailable
        with patch(
            "app.services.forecasting.forecaster.market_data_provider.get_historical_candles",
            new=AsyncMock(side_effect=MarketDataUnavailableError("Upstream down")),
        ):
            err_res = await client.post(
                "/api/v1/ai/forecast",
                json={
                    "symbol": "RELIANCE",
                    "exchange": "NSE",
                    "model_selection": "RANDOM_FOREST",
                    "horizon_days": 5,
                },
                headers=headers,
            )
            assert err_res.status_code == 503

    app.dependency_overrides.clear()
    await test_engine.dispose()
