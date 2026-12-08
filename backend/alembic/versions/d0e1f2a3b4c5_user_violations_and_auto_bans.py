"""create user violations and temporary ban expiry

Revision ID: d0e1f2a3b4c5
Revises: d3e4f5a6b7c8
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d0e1f2a3b4c5"
down_revision: str | Sequence[str] | None = "d3e4f5a6b7c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("banned_until", sa.DateTime(timezone=True)))
    op.create_index(
        "ix_users_status_banned_until",
        "users",
        ["status", "banned_until"],
        unique=False,
    )
    op.create_table(
        "user_violations",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("admin_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_user_violations_id"),
        "user_violations",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_user_violations_user_created",
        "user_violations",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_user_violations_created_at",
        "user_violations",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_user_violations_created_at", table_name="user_violations")
    op.drop_index("ix_user_violations_user_created", table_name="user_violations")
    op.drop_index(op.f("ix_user_violations_id"), table_name="user_violations")
    op.drop_table("user_violations")
    op.drop_index("ix_users_status_banned_until", table_name="users")
    op.drop_column("users", "banned_until")
