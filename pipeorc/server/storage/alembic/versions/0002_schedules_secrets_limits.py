"""agendamentos, segredos e limite de runs por pipeline (Sprint 2)

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("pipelines") as batch:
        batch.add_column(sa.Column("max_parallel_runs", sa.Integer, nullable=False, server_default="1"))

    op.create_table(
        "schedules",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("pipeline_id", sa.String(32), sa.ForeignKey("pipelines.id"), nullable=False),
        sa.Column("cron", sa.String(120), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("missed_policy", sa.String(20), nullable=False),
        sa.Column("max_catchup", sa.Integer, nullable=False),
        sa.Column("overlap_policy", sa.String(20), nullable=False),
        sa.Column("next_fire_at", sa.DateTime, nullable=True),
        sa.Column("last_fire_at", sa.DateTime, nullable=True),
        sa.Column("last_skipped_at", sa.DateTime, nullable=True),
        sa.Column("skipped_count", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_schedules_pipeline_id", "schedules", ["pipeline_id"])
    op.create_index("ix_schedules_next_fire_at", "schedules", ["next_fire_at"])

    op.create_table(
        "secrets",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("project_id", sa.String(32), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("ciphertext", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("project_id", "name", name="uq_secret_project_name"),
    )
    op.create_index("ix_secrets_project_id", "secrets", ["project_id"])


def downgrade() -> None:
    op.drop_table("secrets")
    op.drop_table("schedules")
    with op.batch_alter_table("pipelines") as batch:
        batch.drop_column("max_parallel_runs")
