"""Admin panel: account status and token revocation, staff-managed catalogue, editable career roles

Revision ID: 0012
Revises: 0011

Columns are added with plain ALTER TABLE: rebuilding ``users`` or ``skills`` on SQLite would cascade-delete dependent rows.
New tables get Row Level Security on PostgreSQL (see revision 0011).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
TS = sa.DateTime(timezone=True)
NEW_TABLES = ("career_roles", "career_role_requirements", "catalogue_deletions")


def upgrade() -> None:
    op.add_column("users", sa.Column("status", sa.String(12), server_default="active", nullable=False))
    op.add_column("users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False))
    op.add_column("users", sa.Column("last_seen_at", TS, nullable=True))
    op.add_column("skills", sa.Column("managed_by", sa.String(8), server_default="seed", nullable=False))
    op.create_table(
        "career_roles",
        sa.Column("slug", sa.String(80), nullable=False), sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False), sa.Column("market_notes", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(10), server_default="active", nullable=False), sa.Column("managed_by", sa.String(8), server_default="seed", nullable=False),
        sa.Column("created_at", TS, nullable=False), sa.Column("updated_at", TS, nullable=False),
        sa.CheckConstraint("status IN ('active','archived')", name="ck_career_roles_status_values"),
        sa.PrimaryKeyConstraint("slug", name=op.f("pk_career_roles")))
    op.create_table(
        "career_role_requirements",
        sa.Column("role_slug", sa.String(80), nullable=False), sa.Column("skill_id", sa.String(64), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False), sa.Column("target_level", sa.Float(), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False), sa.Column("critical", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.CheckConstraint("target_level BETWEEN 0 AND 5", name="ck_career_role_requirements_target_range"),
        sa.CheckConstraint("importance BETWEEN 0 AND 1", name="ck_career_role_requirements_importance_range"),
        sa.ForeignKeyConstraint(["role_slug"], ["career_roles.slug"], name=op.f("fk_career_role_requirements_role_slug_career_roles"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.skill_id"], name=op.f("fk_career_role_requirements_skill_id_skills")),
        sa.PrimaryKeyConstraint("role_slug", "skill_id", name=op.f("pk_career_role_requirements")))
    op.create_table(
        "catalogue_deletions",
        sa.Column("kind", sa.String(12), nullable=False), sa.Column("item_key", sa.String(120), nullable=False), sa.Column("deleted_at", TS, nullable=False),
        sa.PrimaryKeyConstraint("kind", "item_key", name=op.f("pk_catalogue_deletions")))
    op.create_index("idx_audit_created", "audit_log", ["created_at"])
    if op.get_context().dialect.name == "postgresql":
        for table in NEW_TABLES:
            op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_index("idx_audit_created", table_name="audit_log")
    op.drop_table("catalogue_deletions")
    op.drop_table("career_role_requirements")
    op.drop_table("career_roles")
    op.drop_column("skills", "managed_by")
    op.drop_column("users", "last_seen_at")
    op.drop_column("users", "token_version")
    op.drop_column("users", "status")
