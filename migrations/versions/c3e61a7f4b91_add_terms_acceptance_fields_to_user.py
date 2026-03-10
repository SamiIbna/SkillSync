"""add terms acceptance fields to user

Revision ID: c3e61a7f4b91
Revises: 9f2b4c7d1a23
Create Date: 2026-03-03 12:15:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "c3e61a7f4b91"
down_revision = "9f2b4c7d1a23"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    user_columns = {col["name"] for col in inspector.get_columns("user")}

    with op.batch_alter_table("user", schema=None) as batch_op:
        if "terms_accepted" not in user_columns:
            batch_op.add_column(sa.Column("terms_accepted", sa.Boolean(), nullable=False, server_default=sa.false()))
        if "terms_accepted_at" not in user_columns:
            batch_op.add_column(sa.Column("terms_accepted_at", sa.DateTime(), nullable=True))
        if "terms_version" not in user_columns:
            batch_op.add_column(sa.Column("terms_version", sa.String(length=32), nullable=False, server_default=""))


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    user_columns = {col["name"] for col in inspector.get_columns("user")}

    with op.batch_alter_table("user", schema=None) as batch_op:
        if "terms_version" in user_columns:
            batch_op.drop_column("terms_version")
        if "terms_accepted_at" in user_columns:
            batch_op.drop_column("terms_accepted_at")
        if "terms_accepted" in user_columns:
            batch_op.drop_column("terms_accepted")

