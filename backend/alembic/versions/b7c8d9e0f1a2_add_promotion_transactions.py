"""add promotion transactions

Revision ID: b7c8d9e0f1a2
Revises: d3e4f5a6b7c8
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7c8d9e0f1a2"
down_revision: str | Sequence[str] | None = "d3e4f5a6b7c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "promotion_transactions",
        sa.Column("organizer_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "currency", sa.String(length=3), server_default="UAH", nullable=False
        ),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("promoted_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payment_gateway_id", sa.String(length=255), nullable=False),
        sa.Column("payment_intent_id", sa.String(length=255), nullable=True),
        sa.Column("refund_id", sa.String(length=255), nullable=True),
        sa.Column("checkout_url", sa.Text(), nullable=True),
        sa.Column("checkout_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "Pending",
                "Success",
                "Failed",
                "Refunded",
                name="promotion_status",
                native_enum=False,
            ),
            server_default="Pending",
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "amount > 0", name="ck_promotion_transactions_amount_positive"
        ),
        sa.CheckConstraint("days >= 1", name="ck_promotion_transactions_days_positive"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organizer_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("payment_gateway_id"),
    )
    op.create_index(
        op.f("ix_promotion_transactions_id"),
        "promotion_transactions",
        ["id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_promotion_transactions_event_id"),
        "promotion_transactions",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_promotion_transactions_organizer_id"),
        "promotion_transactions",
        ["organizer_id"],
        unique=False,
    )
    op.create_index(
        "ix_promotion_transactions_status_created",
        "promotion_transactions",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        "uq_promotion_transactions_event_pending",
        "promotion_transactions",
        ["event_id"],
        unique=True,
        postgresql_where=sa.text("status = 'Pending'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_promotion_transactions_event_pending",
        table_name="promotion_transactions",
        postgresql_where=sa.text("status = 'Pending'"),
    )
    op.drop_index(
        "ix_promotion_transactions_status_created",
        table_name="promotion_transactions",
    )
    op.drop_index(
        op.f("ix_promotion_transactions_organizer_id"),
        table_name="promotion_transactions",
    )
    op.drop_index(
        op.f("ix_promotion_transactions_event_id"),
        table_name="promotion_transactions",
    )
    op.drop_index(
        op.f("ix_promotion_transactions_id"), table_name="promotion_transactions"
    )
    op.drop_table("promotion_transactions")
