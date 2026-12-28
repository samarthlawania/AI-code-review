"""create review jobs table

Revision ID: 91f870b2ce45
Revises: 6332c5e38451
Create Date: 2026-11-08 13:38:03.396+05:30

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "91f870b2ce45"
down_revision: Union[str, Sequence[str], None] = "6332c5e38451"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "review_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("pull_request_number", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="queued",
            nullable=False,
        ),
        sa.Column("error_message", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="ck_review_jobs_status",
        ),
        sa.ForeignKeyConstraint(
            ["repository_id"],
            ["repositories.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_review_jobs_repository_id", "review_jobs", ["repository_id"]
    )
    op.create_index("ix_review_jobs_status", "review_jobs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_review_jobs_status", table_name="review_jobs")
    op.drop_index("ix_review_jobs_repository_id", table_name="review_jobs")
    op.drop_table("review_jobs")
