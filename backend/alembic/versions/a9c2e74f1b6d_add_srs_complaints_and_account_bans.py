"""Add SRS complaints, account bans, and immediate session revocation.

Revision ID: a9c2e74f1b6d
Revises: d0e1f2a3b4c5
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9c2e74f1b6d"
down_revision: str | Sequence[str] | None = "d0e1f2a3b4c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "session_version",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.create_table(
        "account_bans",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("admin_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "issued_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("effects_processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_account_bans_id"), "account_bans", ["id"], unique=False)
    op.create_index(
        "ix_account_bans_expiry",
        "account_bans",
        ["is_active", "expires_at"],
        unique=False,
    )
    op.create_table(
        "complaints",
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("target_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "target_entity",
            sa.String(length=50),
            server_default="Event",
            nullable=False,
        ),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default="Pending",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ban_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ban_id"], ["account_bans.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "author_id", "target_id", name="uq_complaints_author_target"
        ),
    )
    op.create_index(op.f("ix_complaints_id"), "complaints", ["id"], unique=False)
    op.create_index(
        "ix_complaints_target_status_resolved",
        "complaints",
        ["target_user_id", "status", "resolved_at"],
        unique=False,
    )
    op.add_column(
        "user_violations",
        sa.Column("complaint_id", sa.Uuid(), nullable=True),
    )
    op.create_unique_constraint(
        "uq_user_violations_complaint",
        "user_violations",
        ["complaint_id"],
    )
    op.create_foreign_key(
        "fk_user_violations_complaint_id_complaints",
        "user_violations",
        "complaints",
        ["complaint_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.execute(
        sa.text(
            """
            INSERT INTO account_bans
                (id, user_id, admin_id, reason, issued_at, expires_at, is_active)
            SELECT
                gen_random_uuid(),
                id,
                NULL,
                CASE
                    WHEN banned_until IS NULL THEN
                        'Migrated legacy manual ban; original administrator '
                        'attribution is unavailable'
                    ELSE 'Migrated legacy temporary ban'
                END,
                CASE
                    WHEN banned_until IS NULL THEN now()
                    ELSE banned_until - interval '30 days'
                END,
                COALESCE(banned_until, now() + interval '30 days'),
                COALESCE(banned_until, now() + interval '30 days') > now()
            FROM users
            WHERE status = 'Banned'
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE refresh_tokens
            SET revoked = true
            WHERE user_id IN (SELECT id FROM users WHERE status = 'Banned')
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE users
            SET status = CASE
                    WHEN banned_until IS NOT NULL AND banned_until <= now()
                        THEN 'Active'
                    ELSE status
                END,
                banned_until = CASE
                    WHEN banned_until IS NULL THEN now() + interval '30 days'
                    WHEN banned_until <= now() THEN NULL
                    ELSE banned_until
                END,
                session_version = session_version + 1
            WHERE status = 'Banned'
            """
        )
    )

    op.create_index(
        "uq_account_bans_user_active",
        "account_bans",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
        sqlite_where=sa.text("is_active = 1"),
    )


def downgrade() -> None:
    op.drop_index("uq_account_bans_user_active", table_name="account_bans")
    op.drop_constraint(
        "fk_user_violations_complaint_id_complaints",
        "user_violations",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_user_violations_complaint",
        "user_violations",
        type_="unique",
    )
    op.drop_column("user_violations", "complaint_id")
    op.drop_index("ix_complaints_target_status_resolved", table_name="complaints")
    op.drop_index(op.f("ix_complaints_id"), table_name="complaints")
    op.drop_table("complaints")
    op.drop_index("ix_account_bans_expiry", table_name="account_bans")
    op.drop_index(op.f("ix_account_bans_id"), table_name="account_bans")
    op.drop_table("account_bans")
    op.drop_column("users", "session_version")
