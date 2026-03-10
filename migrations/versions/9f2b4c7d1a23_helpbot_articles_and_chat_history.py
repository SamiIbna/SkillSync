"""helpbot articles and chat history

Revision ID: 9f2b4c7d1a23
Revises: 84e6c720b7b3
Create Date: 2026-03-03 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "9f2b4c7d1a23"
down_revision = "84e6c720b7b3"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "help_article" not in tables:
        op.create_table(
            "help_article",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("slug", sa.String(length=120), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("audience", sa.String(length=20), nullable=False),
            sa.Column("tags", sa.String(length=300), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )

    if "chatbot_conversation" not in tables:
        op.create_table(
            "chatbot_conversation",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "chatbot_message" not in tables:
        op.create_table(
            "chatbot_message",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("conversation_id", sa.Integer(), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("meta_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["conversation_id"], ["chatbot_conversation.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "help_article" in inspector.get_table_names():
        article_indexes = {idx["name"] for idx in inspector.get_indexes("help_article")}
        with op.batch_alter_table("help_article", schema=None) as batch_op:
            if "ix_help_article_slug" not in article_indexes:
                batch_op.create_index(batch_op.f("ix_help_article_slug"), ["slug"], unique=True)
            if "ix_help_article_title" not in article_indexes:
                batch_op.create_index(batch_op.f("ix_help_article_title"), ["title"], unique=False)

    if "chatbot_conversation" in inspector.get_table_names():
        conv_indexes = {idx["name"] for idx in inspector.get_indexes("chatbot_conversation")}
        with op.batch_alter_table("chatbot_conversation", schema=None) as batch_op:
            if "ix_chatbot_conversation_user_id" not in conv_indexes:
                batch_op.create_index(batch_op.f("ix_chatbot_conversation_user_id"), ["user_id"], unique=False)

    if "chatbot_message" in inspector.get_table_names():
        msg_indexes = {idx["name"] for idx in inspector.get_indexes("chatbot_message")}
        with op.batch_alter_table("chatbot_message", schema=None) as batch_op:
            if "ix_chatbot_message_conversation_id" not in msg_indexes:
                batch_op.create_index(
                    batch_op.f("ix_chatbot_message_conversation_id"), ["conversation_id"], unique=False
                )


def downgrade():
    with op.batch_alter_table("chatbot_message", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_chatbot_message_conversation_id"))

    with op.batch_alter_table("chatbot_conversation", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_chatbot_conversation_user_id"))

    with op.batch_alter_table("help_article", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_help_article_title"))
        batch_op.drop_index(batch_op.f("ix_help_article_slug"))

    op.drop_table("chatbot_message")
    op.drop_table("chatbot_conversation")
    op.drop_table("help_article")

