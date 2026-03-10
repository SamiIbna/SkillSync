"""bootstrap current schema

Revision ID: 38b9f1a3d2c4
Revises:
Create Date: 2026-03-10 12:30:00.000000

This repository's original Alembic history started after the base tables
already existed. This bootstrap revision provides a real empty-database
starting point and creates the schema expected at the current head.
Later revisions remain in place for historical continuity and are written
to no-op when this baseline has already created the objects they reference.
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "38b9f1a3d2c4"
down_revision = None
branch_labels = None
depends_on = None


def _table_exists(bind, table_name: str) -> bool:
    return table_name in sa.inspect(bind).get_table_names()


def _index_names(bind, table_name: str) -> set[str]:
    if not _table_exists(bind, table_name):
        return set()
    return {idx["name"] for idx in sa.inspect(bind).get_indexes(table_name)}


def upgrade():
    bind = op.get_bind()

    if not _table_exists(bind, "user"):
        op.create_table(
            "user",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=True),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("is_banned", sa.Boolean(), nullable=False),
            sa.Column("terms_accepted", sa.Boolean(), nullable=False),
            sa.Column("terms_accepted_at", sa.DateTime(), nullable=True),
            sa.Column("terms_version", sa.String(length=32), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
    if "ix_user_email" not in _index_names(bind, "user"):
        op.create_index("ix_user_email", "user", ["email"], unique=True)

    if not _table_exists(bind, "student_profile"):
        op.create_table(
            "student_profile",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("full_name", sa.String(length=120), nullable=True),
            sa.Column("skills", sa.Text(), nullable=True),
            sa.Column("bio", sa.Text(), nullable=True),
            sa.Column("cv_text", sa.Text(), nullable=True),
            sa.Column("cv_filename", sa.String(length=255), nullable=True),
            sa.Column("cv_uploaded_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("user_id"),
        )

    if not _table_exists(bind, "sme_profile"):
        op.create_table(
            "sme_profile",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("company_name", sa.String(length=120), nullable=True),
            sa.Column("website", sa.String(length=255), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("company_description", sa.Text(), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("user_id"),
        )

    if not _table_exists(bind, "project"):
        op.create_table(
            "project",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("sme_user_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=150), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("required_skills", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=True),
            sa.Column("mode", sa.String(length=20), nullable=True),
            sa.Column("location", sa.String(length=120), nullable=False),
            sa.Column("duration", sa.String(length=120), nullable=True),
            sa.Column("stipend", sa.String(length=120), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["sme_user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    project_indexes = _index_names(bind, "project")
    if "ix_project_created_at" not in project_indexes:
        op.create_index("ix_project_created_at", "project", ["created_at"], unique=False)
    if "ix_project_location" not in project_indexes:
        op.create_index("ix_project_location", "project", ["location"], unique=False)
    if "ix_project_title" not in project_indexes:
        op.create_index("ix_project_title", "project", ["title"], unique=False)

    if not _table_exists(bind, "application"):
        op.create_table(
            "application",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("project_id", sa.Integer(), nullable=False),
            sa.Column("student_user_id", sa.Integer(), nullable=False),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["project_id"], ["project.id"]),
            sa.ForeignKeyConstraint(["student_user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("project_id", "student_user_id", name="uq_application_project_student"),
        )

    if not _table_exists(bind, "engagement"):
        op.create_table(
            "engagement",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("application_id", sa.Integer(), nullable=False),
            sa.Column("project_id", sa.Integer(), nullable=False),
            sa.Column("sme_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("progress", sa.Integer(), nullable=False),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.Column("final_submission_url", sa.String(length=500), nullable=True),
            sa.Column("final_submission_note", sa.Text(), nullable=True),
            sa.Column("submitted_at", sa.DateTime(), nullable=True),
            sa.Column("approved_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["application_id"], ["application.id"]),
            sa.ForeignKeyConstraint(["project_id"], ["project.id"]),
            sa.ForeignKeyConstraint(["sme_id"], ["user.id"]),
            sa.ForeignKeyConstraint(["student_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    engagement_indexes = _index_names(bind, "engagement")
    if "ix_engagement_application_id" not in engagement_indexes:
        op.create_index("ix_engagement_application_id", "engagement", ["application_id"], unique=True)
    if "ix_engagement_project_id" not in engagement_indexes:
        op.create_index("ix_engagement_project_id", "engagement", ["project_id"], unique=False)
    if "ix_engagement_sme_id" not in engagement_indexes:
        op.create_index("ix_engagement_sme_id", "engagement", ["sme_id"], unique=False)
    if "ix_engagement_student_id" not in engagement_indexes:
        op.create_index("ix_engagement_student_id", "engagement", ["student_id"], unique=False)

    if not _table_exists(bind, "chat_message"):
        op.create_table(
            "chat_message",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("engagement_id", sa.Integer(), nullable=False),
            sa.Column("sender_id", sa.Integer(), nullable=False),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["engagement_id"], ["engagement.id"]),
            sa.ForeignKeyConstraint(["sender_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    chat_message_indexes = _index_names(bind, "chat_message")
    if "ix_chat_message_engagement_id" not in chat_message_indexes:
        op.create_index("ix_chat_message_engagement_id", "chat_message", ["engagement_id"], unique=False)
    if "ix_chat_message_sender_id" not in chat_message_indexes:
        op.create_index("ix_chat_message_sender_id", "chat_message", ["sender_id"], unique=False)

    if not _table_exists(bind, "chat_attachment"):
        op.create_table(
            "chat_attachment",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("message_id", sa.Integer(), nullable=False),
            sa.Column("original_name", sa.String(length=255), nullable=False),
            sa.Column("stored_name", sa.String(length=255), nullable=False),
            sa.Column("file_url", sa.String(length=500), nullable=False),
            sa.Column("mime_type", sa.String(length=120), nullable=True),
            sa.Column("size_bytes", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["message_id"], ["chat_message.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    if "ix_chat_attachment_message_id" not in _index_names(bind, "chat_attachment"):
        op.create_index("ix_chat_attachment_message_id", "chat_attachment", ["message_id"], unique=False)

    if not _table_exists(bind, "workflow_event"):
        op.create_table(
            "workflow_event",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("engagement_id", sa.Integer(), nullable=False),
            sa.Column("actor_id", sa.Integer(), nullable=False),
            sa.Column("from_status", sa.String(length=30), nullable=True),
            sa.Column("to_status", sa.String(length=30), nullable=False),
            sa.Column("note", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["actor_id"], ["user.id"]),
            sa.ForeignKeyConstraint(["engagement_id"], ["engagement.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    workflow_indexes = _index_names(bind, "workflow_event")
    if "ix_workflow_event_actor_id" not in workflow_indexes:
        op.create_index("ix_workflow_event_actor_id", "workflow_event", ["actor_id"], unique=False)
    if "ix_workflow_event_engagement_id" not in workflow_indexes:
        op.create_index("ix_workflow_event_engagement_id", "workflow_event", ["engagement_id"], unique=False)

    if not _table_exists(bind, "certificate_request"):
        op.create_table(
            "certificate_request",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("engagement_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["engagement_id"], ["engagement.id"]),
            sa.ForeignKeyConstraint(["student_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    cert_req_indexes = _index_names(bind, "certificate_request")
    if "ix_certificate_request_engagement_id" not in cert_req_indexes:
        op.create_index("ix_certificate_request_engagement_id", "certificate_request", ["engagement_id"], unique=True)
    if "ix_certificate_request_student_id" not in cert_req_indexes:
        op.create_index("ix_certificate_request_student_id", "certificate_request", ["student_id"], unique=False)

    if not _table_exists(bind, "notification"):
        op.create_table(
            "notification",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("message", sa.String(length=300), nullable=False),
            sa.Column("link", sa.String(length=300), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if not _table_exists(bind, "feedback"):
        op.create_table(
            "feedback",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("application_id", sa.Integer(), nullable=False),
            sa.Column("strengths", sa.Text(), nullable=True),
            sa.Column("improvements", sa.Text(), nullable=True),
            sa.Column("outcome", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["application_id"], ["application.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("application_id"),
        )

    if not _table_exists(bind, "certificate"):
        op.create_table(
            "certificate",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("application_id", sa.Integer(), nullable=False),
            sa.Column("certificate_code", sa.String(length=64), nullable=False),
            sa.Column("issued_at", sa.DateTime(), nullable=True),
            sa.Column("is_revoked", sa.Boolean(), nullable=False),
            sa.Column("revoked_reason", sa.String(length=255), nullable=True),
            sa.Column("revoked_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["application_id"], ["application.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("application_id"),
            sa.UniqueConstraint("certificate_code"),
        )

    if not _table_exists(bind, "setting"):
        op.create_table(
            "setting",
            sa.Column("key", sa.String(length=80), nullable=False),
            sa.Column("value", sa.String(length=255), nullable=False),
            sa.PrimaryKeyConstraint("key"),
        )

    if not _table_exists(bind, "newsletter_subscriber"):
        op.create_table(
            "newsletter_subscriber",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
    if "ix_newsletter_subscriber_email" not in _index_names(bind, "newsletter_subscriber"):
        op.create_index("ix_newsletter_subscriber_email", "newsletter_subscriber", ["email"], unique=True)

    if not _table_exists(bind, "help_article"):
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
    help_article_indexes = _index_names(bind, "help_article")
    if "ix_help_article_slug" not in help_article_indexes:
        op.create_index("ix_help_article_slug", "help_article", ["slug"], unique=True)
    if "ix_help_article_title" not in help_article_indexes:
        op.create_index("ix_help_article_title", "help_article", ["title"], unique=False)

    if not _table_exists(bind, "chatbot_conversation"):
        op.create_table(
            "chatbot_conversation",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    if "ix_chatbot_conversation_user_id" not in _index_names(bind, "chatbot_conversation"):
        op.create_index("ix_chatbot_conversation_user_id", "chatbot_conversation", ["user_id"], unique=False)

    if not _table_exists(bind, "chatbot_message"):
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
    if "ix_chatbot_message_conversation_id" not in _index_names(bind, "chatbot_message"):
        op.create_index("ix_chatbot_message_conversation_id", "chatbot_message", ["conversation_id"], unique=False)

    if not _table_exists(bind, "password_reset_tokens"):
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
        )
    password_reset_indexes = _index_names(bind, "password_reset_tokens")
    if "ix_password_reset_tokens_expires_at" not in password_reset_indexes:
        op.create_index("ix_password_reset_tokens_expires_at", "password_reset_tokens", ["expires_at"], unique=False)
    if "ix_password_reset_tokens_token_hash" not in password_reset_indexes:
        op.create_index("ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True)
    if "ix_password_reset_tokens_user_id" not in password_reset_indexes:
        op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"], unique=False)

    if not _table_exists(bind, "admin_alerts"):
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
    if "ix_admin_alerts_dedupe_key" not in _index_names(bind, "admin_alerts"):
        op.create_index("ix_admin_alerts_dedupe_key", "admin_alerts", ["dedupe_key"], unique=True)


def downgrade():
    bind = op.get_bind()

    for index_name, table_name in [
        ("ix_admin_alerts_dedupe_key", "admin_alerts"),
        ("ix_password_reset_tokens_expires_at", "password_reset_tokens"),
        ("ix_password_reset_tokens_token_hash", "password_reset_tokens"),
        ("ix_password_reset_tokens_user_id", "password_reset_tokens"),
        ("ix_chatbot_message_conversation_id", "chatbot_message"),
        ("ix_chatbot_conversation_user_id", "chatbot_conversation"),
        ("ix_help_article_title", "help_article"),
        ("ix_help_article_slug", "help_article"),
        ("ix_newsletter_subscriber_email", "newsletter_subscriber"),
        ("ix_certificate_request_student_id", "certificate_request"),
        ("ix_certificate_request_engagement_id", "certificate_request"),
        ("ix_workflow_event_engagement_id", "workflow_event"),
        ("ix_workflow_event_actor_id", "workflow_event"),
        ("ix_chat_attachment_message_id", "chat_attachment"),
        ("ix_chat_message_sender_id", "chat_message"),
        ("ix_chat_message_engagement_id", "chat_message"),
        ("ix_engagement_student_id", "engagement"),
        ("ix_engagement_sme_id", "engagement"),
        ("ix_engagement_project_id", "engagement"),
        ("ix_engagement_application_id", "engagement"),
        ("ix_project_title", "project"),
        ("ix_project_location", "project"),
        ("ix_project_created_at", "project"),
        ("ix_user_email", "user"),
    ]:
        if index_name in _index_names(bind, table_name):
            op.drop_index(index_name, table_name=table_name)

    for table_name in [
        "admin_alerts",
        "password_reset_tokens",
        "chatbot_message",
        "chatbot_conversation",
        "help_article",
        "newsletter_subscriber",
        "setting",
        "certificate",
        "feedback",
        "notification",
        "certificate_request",
        "workflow_event",
        "chat_attachment",
        "chat_message",
        "engagement",
        "application",
        "project",
        "sme_profile",
        "student_profile",
        "user",
    ]:
        if _table_exists(bind, table_name):
            op.drop_table(table_name)
