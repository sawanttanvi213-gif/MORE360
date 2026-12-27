"""Participant records need a recorded privacy and security review in the organization workspace.

Revision ID: 0003
Revises: 0002
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TABLES = ("participants", "attendance", "surveys")


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"""CREATE POLICY reviewed ON {table} AS RESTRICTIVE FOR INSERT WITH CHECK (
            (SELECT current_setting('app.data_origin', true)) = 'synthetic'
            OR EXISTS (SELECT 1 FROM org_settings s WHERE s.key = 'privacy_review'))""")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP POLICY reviewed ON {table}")
