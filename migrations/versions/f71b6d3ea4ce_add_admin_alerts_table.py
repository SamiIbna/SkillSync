"""add admin alerts table

Revision ID: f71b6d3ea4ce
Revises: c3e61a7f4b91
Create Date: 2026-03-03 14:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "f71b6d3ea4ce"
down_revision = "c3e61a7f4b91"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "admin_alerts" not in tables:
        op.create_table(
            "admin_alerts",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("dedupe_key", sa.String(length=200), nullable=False),
            sa.Column("severity", sa.String(length=20), nullable=False),
            sa.Column("title", sa.String(length=120), nullable=False),
            sa.Column("message", sa.String(length=255), nullable=False),
            sa.Column("link", sa.String(length=255), nullable=True),
            sa.Column("is_resolved", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )

    indexes = {idx["name"] for idx in inspector.get_indexes("admin_alerts")} if "admin_alerts" in inspector.get_table_names() else set()
    with op.batch_alter_table("admin_alerts", schema=None) as batch_op:
        if "ix_admin_alerts_dedupe_key" not in indexes:
            batch_op.create_index(batch_op.f("ix_admin_alerts_dedupe_key"), ["dedupe_key"], unique=True)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "admin_alerts" not in inspector.get_table_names():
        return

    indexes = {idx["name"] for idx in inspector.get_indexes("admin_alerts")}
    with op.batch_alter_table("admin_alerts", schema=None) as batch_op:
        if "ix_admin_alerts_dedupe_key" in indexes:
            batch_op.drop_index(batch_op.f("ix_admin_alerts_dedupe_key"))

    op.drop_table("admin_alerts")

