"""add notification dedup_key and organizer_subscriptions table

Revision ID: d0e1f2a3b4c5
Revises: c9d0e1f2a3b4
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d0e1f2a3b4c5"
down_revision: str | Sequence[str] | None = "c9d0e1f2a3b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "notifications",
        sa.Column("dedup_key", sa.String(length=200), nullable=True),
    )
    op.create_unique_constraint(
        "uq_notifications_dedup_key", "notifications", ["dedup_key"]
    )

    op.create_table(
        "organizer_subscriptions",
        sa.Column("subscriber_id", sa.Uuid(), nullable=False),
        sa.Column("organizer_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "subscriber_id != organizer_id",
            name="ck_organizer_subscriptions_no_self_follow",
        ),
        sa.ForeignKeyConstraint(["organizer_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscriber_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("subscriber_id", "organizer_id"),
    )
    op.create_index(
        "ix_organizer_subscriptions_organizer_id",
        "organizer_subscriptions",
        ["organizer_id"],
        unique=False,
    )
    op.create_index(
        "ix_organizer_subscriptions_subscriber_created",
        "organizer_subscriptions",
        ["subscriber_id", sa.literal_column("created_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_organizer_subscriptions_subscriber_created",
        table_name="organizer_subscriptions",
    )
    op.drop_index(
        "ix_organizer_subscriptions_organizer_id",
        table_name="organizer_subscriptions",
    )
    op.drop_table("organizer_subscriptions")
    op.drop_constraint("uq_notifications_dedup_key", "notifications", type_="unique")
    op.drop_column("notifications", "dedup_key")
