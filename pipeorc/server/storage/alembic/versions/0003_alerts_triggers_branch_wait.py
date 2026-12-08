"""alertas, gatilhos, branch e wait (Sprint 4)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("runs") as batch:
        batch.add_column(sa.Column("parent_run_id", sa.String(32), nullable=True))
    with op.batch_alter_table("task_runs") as batch:
        batch.add_column(sa.Column("branch_skipped", sa.Boolean, nullable=False, server_default="0"))
        batch.add_column(sa.Column("next_at", sa.DateTime, nullable=True))
    with op.batch_alter_table("attempts") as batch:
        batch.add_column(sa.Column("checks", sa.Integer, nullable=False, server_default="0"))

    op.create_table(
        "alert_rules",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("pipeline_id", sa.String(32), sa.ForeignKey("pipelines.id"), nullable=False),
        sa.Column("channel", sa.String(80), nullable=False),
        sa.Column("target", sa.Text, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_alert_rules_pipeline_id", "alert_rules", ["pipeline_id"])
    op.create_table(
        "alert_deliveries",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("rule_id", sa.String(32), nullable=True),
        sa.Column("run_id", sa.String(32), nullable=True),
        sa.Column("channel", sa.String(80), nullable=False),
        sa.Column("target", sa.Text, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_alert_deliveries_rule_id", "alert_deliveries", ["rule_id"])
    op.create_index("ix_alert_deliveries_run_id", "alert_deliveries", ["run_id"])
    op.create_table(
        "triggers",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("pipeline_id", sa.String(32), sa.ForeignKey("pipelines.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=True),
        sa.Column("upstream_pipeline_id", sa.String(32), nullable=True),
        sa.Column("on", sa.String(20), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_triggers_pipeline_id", "triggers", ["pipeline_id"])
    op.create_index("ix_triggers_token_hash", "triggers", ["token_hash"], unique=True)
    op.create_index("ix_triggers_upstream_pipeline_id", "triggers", ["upstream_pipeline_id"])


def downgrade() -> None:
    op.drop_table("triggers")
    op.drop_table("alert_deliveries")
    op.drop_table("alert_rules")
    with op.batch_alter_table("attempts") as batch:
        batch.drop_column("checks")
    with op.batch_alter_table("task_runs") as batch:
        batch.drop_column("next_at")
        batch.drop_column("branch_skipped")
    with op.batch_alter_table("runs") as batch:
        batch.drop_column("parent_run_id")
