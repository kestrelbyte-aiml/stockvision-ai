"""Integration tests for Phase 10 Platform Upgrade (Dashboard, ARIMA, Accountability, DNA, Quant, Alerts, Journal, Portfolios, Charts)."""

import uuid
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


async def _register_auth_headers(client: AsyncClient) -> dict[str, str]:
    email = f"quant_{uuid.uuid4().hex[:10]}@stockvision.ai"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Quant Upgrade Tester",
            "password": "StrongPassword!123",
            "preferred_currency": "INR",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_phase10_markets_dashboard_detail_and_compare() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = await _register_auth_headers(client)

        # 1. Index & Crypto quotes
        nifty = await client.get(
            "/api/v1/markets/quote", params={"symbol": "NIFTY50", "exchange": "INDEX"}, headers=headers
        )
        assert nifty.status_code == 200, nifty.text
        assert nifty.json()["exchange"] == "INDEX"
        assert nifty.json()["last_price"] > 0

        btc = await client.get(
            "/api/v1/markets/quote", params={"symbol": "BTCUSD", "exchange": "CRYPTO"}, headers=headers
        )
        assert btc.status_code == 200, btc.text
        assert btc.json()["market_status"] == "OPEN"

        # 2. Multi-stock Compare
        comp = await client.get(
            "/api/v1/markets/compare",
            params={"symbols": "RELIANCE:NSE,TCS:NSE", "period": "3mo"},
            headers=headers,
        )
        assert comp.status_code == 200, comp.text
        assert len(comp.json()["items"]) == 2

        # 3. Stock Detail
        det = await client.get(
            "/api/v1/markets/stocks/NSE/RELIANCE/detail",
            params={"interval": "1d", "period": "3mo"},
            headers=headers,
        )
        assert det.status_code == 200, det.text
        body = det.json()
        assert body["quote"]["symbol"] == "RELIANCE"
        assert len(body["history"]["candles"]) > 10
        assert body["stock_dna"] is not None
        assert "momentum_score" in body["stock_dna"]["dna_scores"]

        # 4. Advanced Dashboard
        dash = await client.get("/api/v1/markets/dashboard", headers=headers)
        assert dash.status_code == 200, dash.text
        d_json = dash.json()
        assert len(d_json["indices"]) >= 3
        assert len(d_json["top_gainers"]) >= 1
        assert len(d_json["sectors"]) >= 1
        assert "status" in d_json["fii_dii_activity"]


@pytest.mark.asyncio
async def test_phase10_arima_accountability_dna_and_quant() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = await _register_auth_headers(client)

        # 1. ARIMA Forecasting + Accountability persistence
        fc = await client.post(
            "/api/v1/ai/forecast",
            json={"symbol": "RELIANCE", "exchange": "NSE", "model_selection": "ARIMA", "horizon_days": 7},
            headers=headers,
        )
        assert fc.status_code == 200, fc.text
        m = fc.json()["models"][0]
        assert m["model_type"] == "ARIMA"
        assert 0.0 <= m["bullish_probability"] <= 100.0
        assert len(m["predictions"]) == 7

        acc = await client.get("/api/v1/ai/accountability", headers=headers)
        assert acc.status_code == 200, acc.text
        assert len(acc.json()["leaderboard"]) >= 1
        assert len(acc.json()["evaluations"]) >= 1

        # 2. Monte Carlo Simulator
        mc = await client.post(
            "/api/v1/quant/monte-carlo",
            json={"symbol": "TCS", "exchange": "NSE", "initial_capital": 100000, "horizon_days": 30, "num_simulations": 200},
            headers=headers,
        )
        assert mc.status_code == 200, mc.text
        assert len(mc.json()["fan_series"]) == 31

        # 3. Portfolio Optimizer & Risk Analyzer & Market Twin
        assets = [{"symbol": "RELIANCE", "exchange": "NSE"}, {"symbol": "TCS", "exchange": "NSE"}, {"symbol": "HDFCBANK", "exchange": "NSE"}]
        opt = await client.post("/api/v1/quant/optimize", json={"assets": assets}, headers=headers)
        assert opt.status_code == 200, opt.text
        assert len(opt.json()["portfolios"]) == 4

        holdings = [{"symbol": "RELIANCE", "exchange": "NSE", "value": 50000}, {"symbol": "TCS", "exchange": "NSE", "value": 50000}]
        risk = await client.post("/api/v1/quant/risk-analyze", json={"holdings": holdings}, headers=headers)
        assert risk.status_code == 200, risk.text
        assert "sharpe_ratio" in risk.json()["metrics"]

        twin = await client.post(
            "/api/v1/quant/market-twin",
            json={"scenario": "MARKET_CRASH_15", "holdings": holdings},
            headers=headers,
        )
        assert twin.status_code == 200, twin.text
        assert twin.json()["projected_impact_pct"] < 0

        # 4. Strategy Backtesting & Market Replay & Assistant
        bt = await client.post(
            "/api/v1/quant/backtest",
            json={"symbol": "INFY", "exchange": "NSE", "strategy": "MA_CROSSOVER", "period": "1y"},
            headers=headers,
        )
        assert bt.status_code == 200, bt.text
        assert "sharpe_ratio" in bt.json()["metrics"]

        rep = await client.get("/api/v1/quant/replay/NSE/INFY", params={"period": "3mo"}, headers=headers)
        assert rep.status_code == 200, rep.text
        assert rep.json()["total_bars"] > 10

        asst = await client.post(
            "/api/v1/quant/assistant",
            json={"question": "Analyze RELIANCE risk and outlook"},
            headers=headers,
        )
        assert asst.status_code == 200, asst.text
        assert len(asst.json()["citations"]) >= 1


@pytest.mark.asyncio
async def test_phase10_alerts_portfolios_charts_and_journal() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = await _register_auth_headers(client)

        # 1. Alerts & Notifications (threshold >= 0 guaranteed to trigger on live price)
        al = await client.post(
            "/api/v1/alerts",
            json={"symbol": "RELIANCE", "exchange": "NSE", "condition_type": "PRICE_ABOVE", "threshold_value": 1.0, "note": "Sanity check"},
            headers=headers,
        )
        assert al.status_code == 200, al.text
        ev = await client.post("/api/v1/alerts/evaluate", headers=headers)
        assert ev.status_code == 200, ev.text
        assert ev.json()["triggered_count"] >= 1

        notifs = await client.get("/api/v1/notifications", headers=headers)
        assert notifs.status_code == 200
        assert notifs.json()["unread_count"] >= 1
        assert (await client.post("/api/v1/notifications/read-all", headers=headers)).status_code == 200

        # 2. Custom Portfolios + Holdings + CSV
        pg = await client.post(
            "/api/v1/portfolios",
            json={"name": "Core India Alpha", "benchmark_symbol": "NIFTY50", "currency": "INR"},
            headers=headers,
        )
        assert pg.status_code == 200
        pid = pg.json()["id"]
        assert (
            await client.post(
                f"/api/v1/portfolios/{pid}/holdings",
                json={"symbol": "TCS", "exchange": "NSE", "quantity": 10, "avg_price": 3500},
                headers=headers,
            )
        ).status_code == 200
        assert len((await client.get("/api/v1/portfolios", headers=headers)).json()) == 1
        assert (await client.get(f"/api/v1/portfolios/{pid}/export/csv", headers=headers)).status_code == 200

        # 3. Chart Layouts
        cl = await client.post(
            "/api/v1/charts/layouts",
            json={"name": "Swing Setup", "symbol": "AAPL", "exchange": "NASDAQ", "interval": "1d", "period": "6mo", "chart_type": "HEIKIN_ASHI", "config": {"ema": True, "fib": True}},
            headers=headers,
        )
        assert cl.status_code == 200
        assert len((await client.get("/api/v1/charts/layouts", headers=headers)).json()) == 1

        # 4. Trading Journal & CSV
        je = await client.post(
            "/api/v1/journal",
            json={"symbol": "NVDA", "exchange": "NASDAQ", "side": "BUY", "quantity": 5, "entry_price": 120, "exit_price": 135, "strategy_tag": "Breakout", "emotion_tag": "Calm"},
            headers=headers,
        )
        assert je.status_code == 200
        assert je.json()["realized_pnl"] == 75.0
        j_all = await client.get("/api/v1/journal", headers=headers)
        assert j_all.status_code == 200
        assert j_all.json()["analytics"]["win_rate_pct"] == 100.0
        assert (await client.get("/api/v1/journal/export/csv", headers=headers)).status_code == 200
