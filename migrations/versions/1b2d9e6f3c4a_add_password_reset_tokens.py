"""add password reset tokens

Revision ID: 1b2d9e6f3c4a
Revises: f71b6d3ea4ce
Create Date: 2026-03-03 18:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "1b2d9e6f3c4a"
down_revision = "f71b6d3ea4ce"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "password_reset_tokens" not in tables:
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("used_at", sa.DateTime(), nullable=True),
            sa.Column("created_by_admin", sa.Boolean(), nullable=False),
            sa.Column("created_by_admin_id", sa.Integer(), nullable=True),
            sa.Column("requester_ip", sa.String(length=64), nullable=True),
            sa.ForeignKeyConstraint(["created_by_admin_id"], ["user.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("token_hash"),
        )

    indexes = (
        {idx["name"] for idx in inspector.get_indexes("password_reset_tokens")}
        if "password_reset_tokens" in inspector.get_table_names()
        else set()
    )
    with op.batch_alter_table("password_reset_tokens", schema=None) as batch_op:
        if "ix_password_reset_tokens_user_id" not in indexes:
            batch_op.create_index(batch_op.f("ix_password_reset_tokens_user_id"), ["user_id"], unique=False)
        if "ix_password_reset_tokens_token_hash" not in indexes:
            batch_op.create_index(batch_op.f("ix_password_reset_tokens_token_hash"), ["token_hash"], unique=True)
        if "ix_password_reset_tokens_expires_at" not in indexes:
            batch_op.create_index(batch_op.f("ix_password_reset_tokens_expires_at"), ["expires_at"], unique=False)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "password_reset_tokens" not in inspector.get_table_names():
        return

    indexes = {idx["name"] for idx in inspector.get_indexes("password_reset_tokens")}
    with op.batch_alter_table("password_reset_tokens", schema=None) as batch_op:
        if "ix_password_reset_tokens_expires_at" in indexes:
            batch_op.drop_index(batch_op.f("ix_password_reset_tokens_expires_at"))
        if "ix_password_reset_tokens_token_hash" in indexes:
            batch_op.drop_index(batch_op.f("ix_password_reset_tokens_token_hash"))
        if "ix_password_reset_tokens_user_id" in indexes:
            batch_op.drop_index(batch_op.f("ix_password_reset_tokens_user_id"))

    op.drop_table("password_reset_tokens")
