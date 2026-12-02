"""upgrade_terminal_schema

Revision ID: f3a9c21b8e04
Revises: e8b3c19a4f02
Create Date: 2026-12-02 14:05:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f3a9c21b8e04"
down_revision: Union[str, Sequence[str], None] = "e8b3c19a4f02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POSTGRES_EXCHANGE_ENUMS = (
    "exchange_code_enum",
    "order_exchange_enum",
    "position_exchange_enum",
    "forecast_exchange_enum",
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            for enum_name in POSTGRES_EXCHANGE_ENUMS:
                op.execute(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS 'INDEX'")
                op.execute(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS 'CRYPTO'")
            op.execute("ALTER TYPE forecast_model_enum ADD VALUE IF NOT EXISTS 'ARIMA'")

    op.create_table(
        "forecast_evaluations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("forecast_run_id", sa.String(length=36), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("model_type", sa.String(length=30), nullable=False),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("forecast_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("target_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reference_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("predicted_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("lower_bound", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("upper_bound", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("actual_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("abs_error", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("pct_error", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("direction_correct", sa.Boolean(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["forecast_run_id"], ["forecast_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_forecast_evaluations_forecast_run_id"), "forecast_evaluations", ["forecast_run_id"], unique=False)
    op.create_index(op.f("ix_forecast_evaluations_model_type"), "forecast_evaluations", ["model_type"], unique=False)
    op.create_index(op.f("ix_forecast_evaluations_status"), "forecast_evaluations", ["status"], unique=False)
    op.create_index(op.f("ix_forecast_evaluations_symbol"), "forecast_evaluations", ["symbol"], unique=False)
    op.create_index(op.f("ix_forecast_evaluations_target_date"), "forecast_evaluations", ["target_date"], unique=False)

    op.create_table(
        "price_alerts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("condition_type", sa.String(length=30), nullable=False),
        sa.Column("threshold_value", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("note", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("triggered_count", sa.Integer(), nullable=False),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_price_alerts_symbol"), "price_alerts", ["symbol"], unique=False)
    op.create_index(op.f("ix_price_alerts_user_id"), "price_alerts", ["user_id"], unique=False)

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("alert_id", sa.String(length=36), nullable=True),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_notifications_is_read"), "notifications", ["is_read"], unique=False)
    op.create_index(op.f("ix_notifications_user_id"), "notifications", ["user_id"], unique=False)

    op.create_table(
        "trading_journal_entries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=True),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("side", sa.String(length=10), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("entry_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("exit_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("realized_pnl", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("strategy_tag", sa.String(length=60), nullable=True),
        sa.Column("emotion_tag", sa.String(length=40), nullable=True),
        sa.Column("setup_notes", sa.Text(), nullable=True),
        sa.Column("lessons_learned", sa.Text(), nullable=True),
        sa.Column("trade_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_trading_journal_entries_symbol"), "trading_journal_entries", ["symbol"], unique=False)
    op.create_index(op.f("ix_trading_journal_entries_user_id"), "trading_journal_entries", ["user_id"], unique=False)

    op.create_table(
        "saved_chart_layouts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("interval", sa.String(length=10), nullable=False),
        sa.Column("period", sa.String(length=10), nullable=False),
        sa.Column("chart_type", sa.String(length=20), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_saved_chart_layouts_user_id"), "saved_chart_layouts", ["user_id"], unique=False)

    op.create_table(
        "backtest_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("strategy_name", sa.String(length=50), nullable=False),
        sa.Column("params_json", sa.JSON(), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_backtest_runs_symbol"), "backtest_runs", ["symbol"], unique=False)
    op.create_index(op.f("ix_backtest_runs_user_id"), "backtest_runs", ["user_id"], unique=False)

    op.create_table(
        "portfolio_groups",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("benchmark_symbol", sa.String(length=30), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_portfolio_groups_user_id"), "portfolio_groups", ["user_id"], unique=False)

    op.create_table(
        "portfolio_holdings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("portfolio_id", sa.String(length=36), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("avg_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolio_groups.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("portfolio_id", "symbol", "exchange", name="uq_portfolio_symbol_exchange"),
    )
    op.create_index(op.f("ix_portfolio_holdings_portfolio_id"), "portfolio_holdings", ["portfolio_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_portfolio_holdings_portfolio_id"), table_name="portfolio_holdings")
    op.drop_table("portfolio_holdings")
    op.drop_index(op.f("ix_portfolio_groups_user_id"), table_name="portfolio_groups")
    op.drop_table("portfolio_groups")
    op.drop_index(op.f("ix_backtest_runs_user_id"), table_name="backtest_runs")
    op.drop_index(op.f("ix_backtest_runs_symbol"), table_name="backtest_runs")
    op.drop_table("backtest_runs")
    op.drop_index(op.f("ix_saved_chart_layouts_user_id"), table_name="saved_chart_layouts")
    op.drop_table("saved_chart_layouts")
    op.drop_index(op.f("ix_trading_journal_entries_user_id"), table_name="trading_journal_entries")
    op.drop_index(op.f("ix_trading_journal_entries_symbol"), table_name="trading_journal_entries")
    op.drop_table("trading_journal_entries")
    op.drop_index(op.f("ix_notifications_user_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_is_read"), table_name="notifications")
    op.drop_table("notifications")
    op.drop_index(op.f("ix_price_alerts_user_id"), table_name="price_alerts")
    op.drop_index(op.f("ix_price_alerts_symbol"), table_name="price_alerts")
    op.drop_table("price_alerts")
    op.drop_index(op.f("ix_forecast_evaluations_target_date"), table_name="forecast_evaluations")
    op.drop_index(op.f("ix_forecast_evaluations_symbol"), table_name="forecast_evaluations")
    op.drop_index(op.f("ix_forecast_evaluations_status"), table_name="forecast_evaluations")
    op.drop_index(op.f("ix_forecast_evaluations_model_type"), table_name="forecast_evaluations")
    op.drop_index(op.f("ix_forecast_evaluations_forecast_run_id"), table_name="forecast_evaluations")
    op.drop_table("forecast_evaluations")
