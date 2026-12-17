"""Written parts of a practical-task submission: technical decisions, challenges, learnings

Revision ID: 0015
Revises: 0014
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = ("decisions", "challenges", "learnings")


def upgrade() -> None:
    with op.batch_alter_table("learner_practical_tasks") as b:
        for name in COLUMNS:
            b.add_column(sa.Column(name, sa.Text(), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("learner_practical_tasks") as b:
        for name in COLUMNS:
            b.drop_column(name)
