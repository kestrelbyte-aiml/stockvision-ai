"""add_forex_exchange_enum_value

Revision ID: d4f8a12b9e01
Revises: 958ecc496eb3
Create Date: 2026-12-01 18:02:00.000000
"""

from typing import Sequence, Union

from alembic import op

revision: str = "d4f8a12b9e01"
down_revision: Union[str, Sequence[str], None] = "958ecc496eb3"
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
                op.execute(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS 'FOREX'")


def downgrade() -> None:
    # PostgreSQL does not support dropping enum values safely in place.
    pass
