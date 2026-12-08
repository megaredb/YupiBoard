"""merge push devices and promotion transactions heads

Revision ID: c9d0e1f2a3b4
Revises: a8b9c0d1e2f3, b7c8d9e0f1a2
"""

from collections.abc import Sequence

revision: str = "c9d0e1f2a3b4"
down_revision: str | Sequence[str] | None = ("a8b9c0d1e2f3", "b7c8d9e0f1a2")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Both branches only add independent tables, so the merge has nothing to reconcile.
    pass


def downgrade() -> None:
    pass
