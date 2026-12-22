"""Persist log batches, source snapshots and investigation reports."""
from alembic import op
import sqlalchemy as sa
revision = "0002_intelligence"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None

def base():
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    ]

def upgrade():
    op.create_table("log_batches", *base(), sa.Column("name", sa.String(120), nullable=False), sa.Column("event_count", sa.Integer(), nullable=False), sa.Column("events", sa.JSON(), nullable=False))
    op.create_table("source_snapshots", *base(), sa.Column("label", sa.String(180), nullable=False), sa.Column("revision", sa.String(80), nullable=False), sa.Column("files", sa.JSON(), nullable=False))
    op.create_table("investigations", *base(), sa.Column("batch_id", sa.String(36), sa.ForeignKey("log_batches.id", ondelete="CASCADE"), nullable=False), sa.Column("snapshot_id", sa.String(36), sa.ForeignKey("source_snapshots.id", ondelete="SET NULL"), nullable=True), sa.Column("report", sa.JSON(), nullable=False))
    for table in ("log_batches","source_snapshots","investigations"):
        op.create_index("ix_"+table+"_project_id", table, ["project_id"])

def downgrade():
    for table in ("investigations","source_snapshots","log_batches"):
        op.drop_table(table)
