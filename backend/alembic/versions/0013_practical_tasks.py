"""Learner progress on practical tasks

Revision ID: 0013
Revises: 0012
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "learner_practical_tasks",
        sa.Column("learner_id", sa.String(64), nullable=False), sa.Column("skill_id", sa.String(64), nullable=False),
        sa.Column("checked", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False), sa.Column("link", sa.Text(), server_default="", nullable=False),
        sa.Column("note", sa.Text(), server_default="", nullable=False), sa.Column("done", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("completed_at", TS, nullable=True), sa.Column("updated_at", TS, nullable=False),
        sa.PrimaryKeyConstraint("learner_id", "skill_id", name=op.f("pk_learner_practical_tasks")))
    if op.get_context().dialect.name == "postgresql":      # see revision 0011
        op.execute('ALTER TABLE "learner_practical_tasks" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_table("learner_practical_tasks")
