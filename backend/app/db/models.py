"""Core relational database schema for STOCKVISION AI."""

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now


def new_uuid() -> str:
    """Generate a string UUID suitable for PostgreSQL and SQLite."""
    return str(uuid.uuid4())


class AccountType(str, enum.Enum):
    """Strict account execution isolation modes."""

    DEMO = "DEMO"
    LIVE = "LIVE"


class OrderSide(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, enum.Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP_LOSS = "STOP_LOSS"


class OrderStatus(str, enum.Enum):
    PENDING = "PENDING"
    FILLED = "FILLED"
    PARTIAL = "PARTIAL"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class ExchangeCode(str, enum.Enum):
    NSE = "NSE"
    BSE = "BSE"
    NASDAQ = "NASDAQ"
    NYSE = "NYSE"
    FOREX = "FOREX"
    INDEX = "INDEX"
    CRYPTO = "CRYPTO"


class ForecastModelType(str, enum.Enum):
    LSTM = "LSTM"
    RANDOM_FOREST = "RANDOM_FOREST"
    XGBOOST = "XGBOOST"
    ARIMA = "ARIMA"


class SentimentLabel(str, enum.Enum):
    BULLISH = "BULLISH"
    NEUTRAL = "NEUTRAL"
    BEARISH = "BEARISH"


class ForumCategory(str, enum.Enum):
    GENERAL = "GENERAL"
    NSE_BSE = "NSE_BSE"
    US_MARKETS = "US_MARKETS"
    FOREX = "FOREX"
    AI_STRATEGIES = "AI_STRATEGIES"


class User(Base, TimestampMixin):
    """Application user identity and platform preferences."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    active_account_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    trading_accounts: Mapped[list["TradingAccount"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    watchlists: Mapped[list["Watchlist"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class TradingAccount(Base, TimestampMixin):
    """Isolated trading ledger: DEMO (₹10,00,000 virtual) vs LIVE (broker)."""

    __tablename__ = "trading_accounts"
    __table_args__ = (
        CheckConstraint("cash_balance >= 0", name="ck_trading_accounts_non_negative_cash"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    account_type: Mapped[AccountType] = mapped_column(
        SAEnum(AccountType, name="account_type_enum"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    broker_name: Mapped[str] = mapped_column(String(40), default="PAPER", nullable=False)
    cash_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), default=Decimal("1000000.0000"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="trading_accounts")
    broker_connection: Mapped[Optional["BrokerConnection"]] = relationship(
        back_populates="trading_account", uselist=False, cascade="all, delete-orphan"
    )
    orders: Mapped[list["Order"]] = relationship(
        back_populates="trading_account", cascade="all, delete-orphan"
    )
    positions: Mapped[list["Position"]] = relationship(
        back_populates="trading_account", cascade="all, delete-orphan"
    )
    ledger_transactions: Mapped[list["LedgerTransaction"]] = relationship(
        back_populates="trading_account", cascade="all, delete-orphan"
    )
    risk_rule: Mapped[Optional["RiskRule"]] = relationship(
        back_populates="trading_account", uselist=False, cascade="all, delete-orphan"
    )


class BrokerConnection(Base, TimestampMixin):
    """Encrypted external broker session attached strictly to a LIVE account."""

    __tablename__ = "broker_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    account_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trading_accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    broker_provider: Mapped[str] = mapped_column(String(40), nullable=False)
    encrypted_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), default="DISCONNECTED", nullable=False)

    trading_account: Mapped["TradingAccount"] = relationship(back_populates="broker_connection")


class Instrument(Base, TimestampMixin):
    """Tradeable equity instrument across Indian and International exchanges."""

    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("symbol", "exchange", name="uq_instruments_symbol_exchange"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    symbol: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    exchange: Mapped[ExchangeCode] = mapped_column(
        SAEnum(ExchangeCode, name="exchange_code_enum"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    sector: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)
    lot_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    tick_size: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0500"), nullable=False
    )


class Watchlist(Base, TimestampMixin):
    """User-curated watchlist of Indian and International stocks."""

    __tablename__ = "watchlists"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)

    user: Mapped["User"] = relationship(back_populates="watchlists")
    items: Mapped[list["WatchlistItem"]] = relationship(
        back_populates="watchlist", cascade="all, delete-orphan"
    )


class WatchlistItem(Base, TimestampMixin):
    """Individual stock entry inside a user watchlist."""

    __tablename__ = "watchlist_items"
    __table_args__ = (
        UniqueConstraint("watchlist_id", "instrument_id", name="uq_watchlist_instrument"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    watchlist_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("watchlists.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    watchlist: Mapped["Watchlist"] = relationship(back_populates="items")


class Order(Base, TimestampMixin):
    """Order ticket bound to a single DEMO or LIVE trading account."""

    __tablename__ = "orders"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_orders_positive_qty"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trading_accounts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    account_type: Mapped[AccountType] = mapped_column(
        SAEnum(AccountType, name="order_account_type_enum"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    exchange: Mapped[ExchangeCode] = mapped_column(
        SAEnum(ExchangeCode, name="order_exchange_enum"), nullable=False
    )
    side: Mapped[OrderSide] = mapped_column(
        SAEnum(OrderSide, name="order_side_enum"), nullable=False
    )
    order_type: Mapped[OrderType] = mapped_column(
        SAEnum(OrderType, name="order_type_enum"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    limit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    stop_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    status: Mapped[OrderStatus] = mapped_column(
        SAEnum(OrderStatus, name="order_status_enum"), default=OrderStatus.PENDING, nullable=False
    )
    broker_order_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    trading_account: Mapped["TradingAccount"] = relationship(back_populates="orders")
    trades: Mapped[list["Trade"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class Trade(Base):
    """Immutable execution fill generated when an order executes."""

    __tablename__ = "trades"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    order_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trading_accounts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    executed_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    executed_qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    fees: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship(back_populates="trades")


class Position(Base, TimestampMixin):
    """Net open holding per trading account and symbol."""

    __tablename__ = "positions"
    __table_args__ = (
        UniqueConstraint("account_id", "symbol", "exchange", name="uq_account_symbol_exchange"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trading_accounts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    exchange: Mapped[ExchangeCode] = mapped_column(
        SAEnum(ExchangeCode, name="position_exchange_enum"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    avg_entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    realized_pnl: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), default=Decimal("0.0000"), nullable=False
    )

    trading_account: Mapped["TradingAccount"] = relationship(back_populates="positions")


class LedgerTransaction(Base):
    """Append-only cash movement log for auditability and balance verification."""

    __tablename__ = "ledger_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trading_accounts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    entry_type: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    trading_account: Mapped["TradingAccount"] = relationship(back_populates="ledger_transactions")


class RiskRule(Base, TimestampMixin):
    """Pre-trade risk thresholds enforced per trading account."""

    __tablename__ = "risk_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    account_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trading_accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    max_position_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), default=Decimal("25.00"), nullable=False
    )
    max_daily_loss: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), default=Decimal("50000.0000"), nullable=False
    )
    max_open_orders: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    require_stop_loss: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    kill_switch_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    trading_account: Mapped["TradingAccount"] = relationship(back_populates="risk_rule")


class ForecastRun(Base):
    """Persisted AI price forecasting run with evaluation metrics and predictions."""

    __tablename__ = "forecast_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    symbol: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    exchange: Mapped[ExchangeCode] = mapped_column(
        SAEnum(ExchangeCode, name="forecast_exchange_enum"), nullable=False
    )
    timeframe: Mapped[str] = mapped_column(String(20), default="1d", nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    model_type: Mapped[ForecastModelType] = mapped_column(
        SAEnum(ForecastModelType, name="forecast_model_enum"), nullable=False
    )
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    predictions_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class NewsSentiment(Base):
    """Market news article metadata paired with NLP sentiment analysis."""

    __tablename__ = "news_sentiment"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    symbol: Mapped[Optional[str]] = mapped_column(String(30), index=True, nullable=True)
    headline: Mapped[str] = mapped_column(String(400), nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    url: Mapped[str] = mapped_column(String(600), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sentiment_label: Mapped[SentimentLabel] = mapped_column(
        SAEnum(SentimentLabel, name="sentiment_label_enum"), nullable=False
    )
    sentiment_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ForumPost(Base, TimestampMixin):
    """Community trader forum thread with optional market ticker tag."""

    __tablename__ = "forum_posts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(30), index=True, default="GENERAL", nullable=False)
    symbol: Mapped[Optional[str]] = mapped_column(String(30), index=True, nullable=True)
    exchange: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    sentiment_bias: Mapped[str] = mapped_column(String(20), default="NEUTRAL", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    likes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    comments: Mapped[list["ForumComment"]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )
    likes: Mapped[list["ForumPostLike"]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )


class ForumComment(Base):
    """Reply comment on a trader forum discussion thread."""

    __tablename__ = "forum_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    post_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("forum_posts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    post: Mapped["ForumPost"] = relationship(back_populates="comments")


class ForumPostLike(Base):
    """Per-user upvote record preventing duplicate likes on a forum thread."""

    __tablename__ = "forum_post_likes"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uq_forum_post_like_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    post_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("forum_posts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    post: Mapped["ForumPost"] = relationship(back_populates="likes")


class ForecastEvaluation(Base):
    """Immutable Prediction Accountability ledger tracking forecast vs actual close."""

    __tablename__ = "forecast_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    forecast_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("forecast_runs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    model_type: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    model_version: Mapped[str] = mapped_column(String(40), default="v2.0", nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    forecast_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    target_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    reference_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    predicted_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    lower_bound: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    upper_bound: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    actual_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    abs_error: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    pct_error: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    direction_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING", index=True, nullable=False)
    evaluated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PriceAlert(Base, TimestampMixin):
    """User-configured alert rule checked against verified market quotes and indicators."""

    __tablename__ = "price_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    condition_type: Mapped[str] = mapped_column(String(30), nullable=False)
    threshold_value: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    triggered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Notification(Base):
    """Persistent in-app notification centre item generated by alerts or platform events."""

    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    alert_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    category: Mapped[str] = mapped_column(String(30), default="ALERT", nullable=False)
    symbol: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class TradingJournalEntry(Base, TimestampMixin):
    """Persistent trade journal entry capturing strategy, emotion, notes, and realized outcome."""

    __tablename__ = "trading_journal_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    account_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    symbol: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    exit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    realized_pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    strategy_tag: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    emotion_tag: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    setup_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lessons_learned: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trade_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class SavedChartLayout(Base, TimestampMixin):
    """Saved Chart Studio indicator, chart-type, and drawing configuration."""

    __tablename__ = "saved_chart_layouts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    interval: Mapped[str] = mapped_column(String(10), default="1d", nullable=False)
    period: Mapped[str] = mapped_column(String(10), default="6mo", nullable=False)
    chart_type: Mapped[str] = mapped_column(String(20), default="CANDLESTICK", nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False)


class BacktestRun(Base):
    """Persisted strategy backtesting result for quantitative comparison."""

    __tablename__ = "backtest_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    strategy_name: Mapped[str] = mapped_column(String(50), nullable=False)
    params_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class PortfolioGroup(Base, TimestampMixin):
    """Named multi-asset research or strategy portfolio managed by the user."""

    __tablename__ = "portfolio_groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    benchmark_symbol: Mapped[str] = mapped_column(String(30), default="NIFTY50", nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)

    holdings: Mapped[list["PortfolioHolding"]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )


class PortfolioHolding(Base, TimestampMixin):
    """Single instrument allocation inside a custom PortfolioGroup."""

    __tablename__ = "portfolio_holdings"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "symbol", "exchange", name="uq_portfolio_symbol_exchange"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolio_groups.id", ondelete="CASCADE"), index=True, nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    avg_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    portfolio: Mapped["PortfolioGroup"] = relationship(back_populates="holdings")
