"""Use the organization's own department names. Names someone has already changed are left alone.

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

NAMES = [
    ("MARKETING", "Marketing and MORETV", "Marketing & MOREtv"),
    ("DIGITAL", "Website and Digital", "Website & Digital Management"),
    ("ADMIN", "Administration", "Administration & Business Operations"),
]


def rename(pairs: list[tuple[str, str, str]]) -> None:
    # The table owner runs migrations and is not subject to the row policies, so every workspace is covered.
    for code, old, new in pairs:
        op.execute(sa.text("UPDATE departments SET name = :new WHERE code = :code AND name = :old").bindparams(code=code, old=old, new=new))


def upgrade() -> None:
    rename(NAMES)


def downgrade() -> None:
    rename([(code, new, old) for code, old, new in NAMES])
