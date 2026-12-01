# STOCKVISION AI

**STOCKVISION AI** is a full-stack stock market visualization, paper/live trading, and AI forecasting platform supporting **Indian (`NSE`, `BSE`)** and **International (`NASDAQ`, `NYSE`)** equities.

---

## Core Architecture & Features

- **Strict Demo vs. Live Account Isolation:**
  - Every registered user receives an isolated **`DEMO` Paper Account** initialized with **₹10,00,000.00 virtual capital** and an immutable cash ledger (`INITIAL_VIRTUAL_CREDIT`).
  - **`LIVE` Broker Accounts** are stored as separate entities with Fernet-encrypted credentials (`cryptography`), mandatory 2-step order confirmation, and zero access to paper trading funds.
- **Verified Market Data & Interactive Charts:**
  - Async Yahoo Finance adapter (`httpx` + OS `truststore` TLS) with explicit data provenance (`source`, `feed_type`, `is_delayed`, `as_of_utc`) and IST/US Eastern exchange market-hours status.
  - **TradingView Lightweight Charts** (`lightweight-charts`) with candlestick & volume series, `SMA 20/50`, `EMA 12`, `Bollinger Bands`, `VWAP`, `RSI (14)`, and `MACD (12, 26, 9)` plus `/ws/quotes` WebSocket updates.
  - Never fabricates synthetic prices when upstream market providers are unavailable (`503 Service Unavailable`).
- **Watchlists, Technical Screener & NLP News Sentiment:**
  - Persistent user watchlists with concurrent live quote enrichment.
  - Multi-market stock screener scanning RSI(14), SMA(20/50), and MACD crossovers across Indian and US equities.
  - Live Yahoo Finance & Google News RSS headlines scored with finance-tuned VADER NLP polarity (`BULLISH`, `NEUTRAL`, `BEARISH`).
- **Demo Trading Engine & Risk Guardrails:**
  - `MARKET`, `LIMIT`, and `STOP_LOSS` paper execution with `USD/INR` FX conversion (`USDINR=X`), weighted-average holdings, unrealized/realized P&L, trading history, and ₹10,00,000 demo reset.
  - Configurable `RiskRule` limits (`max_position_pct`, `max_daily_loss`, `max_open_orders`, `require_stop_loss`) and an **Emergency Kill Switch**.
- **AI Forecasting Lab:**
  - Trains and benchmarks **Random Forest (`scikit-learn`)**, **XGBoost (`xgboost`)**, and **LSTM (`tensorflow.keras`)** on 2 years of verified OHLCV using strict chronological 80/20 splits (no data leakage).
  - Visualizes walk-forward validation curves, 1–14 day forecasts with 95% confidence bands, `RMSE`/`MAE`/`MAPE`/Directional Accuracy metrics, and feature importances.
- **Live Broker Gateway:**
  - Pluggable adapters for **Zerodha Kite Connect** (`NSE`/`BSE`), **Upstox** (`NSE`/`BSE`), and **Alpaca Markets** (`NASDAQ`/`NYSE`) with Fernet credential encryption at rest and 2-step signed confirmation tokens.

---

## Folder Structure

```text
Market Pulse/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── alembic/                 # Async SQLAlchemy migrations
│   ├── app/
│   │   ├── api/v1/              # Auth, Accounts, Markets, Watchlists, Screener, News, Trading, Risk, AI, Broker
│   │   ├── core/                # Settings, JWT/bcrypt security, Fernet vault
│   │   ├── db/                  # Async engine, session, 13-table relational ORM
│   │   ├── schemas/             # Pydantic v2 contracts
│   │   ├── services/            # Market Data, Watchlists, Screener, News, Trading, Forecasting, Broker
│   │   └── ws/                  # /ws/quotes WebSocket stream
│   ├── requirements.txt
│   └── tests/                   # Pytest unit & end-to-end suites
└── frontend/
    ├── src/
    │   ├── components/          # AppShell, ErrorBoundary, CandlestickChart, ForecastChart
    │   ├── context/             # AuthContext (JWT + active DEMO/LIVE mode)
    │   ├── hooks/               # useQuoteStream WebSocket hook
    │   ├── pages/               # Markets, DemoTrading, ForecastLab, ScreenerWatchlists, News, LiveBroker, Accounts, SystemStatus
    │   ├── services/            # Typed Axios API client
    │   └── types/               # TypeScript domain models
    └── package.json
```

---

## Local Setup & Execution

### 1. Environment Configuration
Copy `.env.example` to `.env` and update values as needed.
- For **PostgreSQL / Supabase**, set `DATABASE_URL=postgresql+asyncpg://<user>:<password>@<host>:5432/<db>` (standard `postgres://` or `postgresql://` URIs are automatically normalized to `postgresql+asyncpg://`).
- For zero-config local development, `sqlite+aiosqlite:///./stockvision_dev.db` is used by default.
- In production (`APP_ENV=production`), configure strong `JWT_SECRET_KEY` (32+ chars) and `ENCRYPTION_KEY`.

### 2. Backend (FastAPI)
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 3. Frontend (React + TypeScript + Vite)
*(On Windows PowerShell where `.ps1` execution is restricted, use `npm.cmd`. If behind a corporate/OS root CA proxy, set `$env:NODE_OPTIONS="--use-system-ca"` before `npm.cmd install`.)*

```powershell
cd frontend
npm.cmd run dev
```

Open `http://localhost:5173` in your browser (Vite proxies `/api` and `/ws` to `http://127.0.0.1:8000`).

---

## Verification Commands

### Backend Tests (`pytest`)
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Production Build
```powershell
cd frontend
npm.cmd run build
```
