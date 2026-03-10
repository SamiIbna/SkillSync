"""enforce-application-uniqueness

Revision ID: a0ac1f81bdb9
Revises: 
Create Date: 2026-02-24 19:43:06.783349

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a0ac1f81bdb9'
down_revision = '38b9f1a3d2c4'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "application" not in inspector.get_table_names():
        return

    for unique in inspector.get_unique_constraints("application"):
        if unique.get("name") == "uq_application_project_student":
            return
        if unique.get("column_names") == ["project_id", "student_user_id"]:
            return

    for index in inspector.get_indexes("application"):
        if index.get("unique") and index.get("column_names") == ["project_id", "student_user_id"]:
            return

    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.create_unique_constraint('uq_application_project_student', ['project_id', 'student_user_id'])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "application" not in inspector.get_table_names():
        return

    has_constraint = False
    for unique in inspector.get_unique_constraints("application"):
        if unique.get("name") == "uq_application_project_student":
            has_constraint = True
            break

    if not has_constraint:
        return

    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.drop_constraint('uq_application_project_student', type_='unique')
