"""Requests for reviewer access, decided by an administrator

Revision ID: 0016
Revises: 0015
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "access_requests",
        sa.Column("user_id", sa.String(64), nullable=False), sa.Column("status", sa.String(10), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False), sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_by", sa.String(64), nullable=True),
        sa.CheckConstraint("status IN ('pending','approved','declined')", name=op.f("ck_access_requests_status_values")),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_access_requests")))
    if op.get_context().dialect.name == "postgresql":      # see revision 0011
        op.execute('ALTER TABLE "access_requests" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_table("access_requests")
