"""Courses edited by staff in the admin panel

Revision ID: 0014
Revises: 0013
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "skill_courses",
        sa.Column("skill_slug", sa.String(120), nullable=False), sa.Column("skill_name", sa.String(120), nullable=False),
        sa.Column("modules", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_by", sa.String(64), nullable=True),
        sa.PrimaryKeyConstraint("skill_slug", name=op.f("pk_skill_courses")))
    if op.get_context().dialect.name == "postgresql":      # see revision 0011
        op.execute('ALTER TABLE "skill_courses" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_table("skill_courses")
