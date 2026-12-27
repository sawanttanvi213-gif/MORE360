"""Limit marketing to the four social pages MORE runs: LinkedIn, YouTube, Instagram and TikTok.

Rows saved earlier with another channel are kept as they are. The new rule applies to everything saved from now on.

Revision ID: 0005
Revises: 0004
"""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

OLD = ("Instagram", "Facebook", "YouTube", "LinkedIn", "Email", "Google Ads")
NEW = ("LinkedIn", "YouTube", "Instagram", "TikTok")
KINDS = ("Short video", "Long video", "Image", "Carousel", "Article")


def allow(table: str, column: str, options: tuple[str, ...]) -> None:
    name, values = f"ck_{table}_{column}_options", ", ".join(f"'{o}'" for o in options)
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {name}")
    op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} CHECK ({column} IN ({values})) NOT VALID")


def upgrade() -> None:
    allow("campaigns", "channel", NEW)
    allow("marketing_posts", "channel", NEW)
    allow("marketing_posts", "content_type", KINDS)


def downgrade() -> None:
    allow("campaigns", "channel", OLD)
    allow("marketing_posts", "channel", OLD)
    allow("marketing_posts", "content_type", (*KINDS, "Newsletter"))
