"""Add durable job identity, retry and lease state.

Revision ID: 0003_job_leases
Revises: 0002_document_chunks
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_job_leases"
down_revision = "0002_document_chunks"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("idempotency_key", sa.String(128), nullable=True))
    op.add_column("jobs", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column(
        "jobs", sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3")
    )
    op.add_column("jobs", sa.Column("available_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("jobs", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("jobs", sa.Column("lease_token", sa.Uuid(), nullable=True))
    op.add_column("jobs", sa.Column("failure_code", sa.String(64), nullable=True))
    op.create_index(
        "ux_jobs_owner_idempotency", "jobs", ["owner_id", "idempotency_key"], unique=True
    )


def downgrade():
    op.drop_index("ux_jobs_owner_idempotency", table_name="jobs")
    for name in (
        "failure_code",
        "lease_token",
        "lease_expires_at",
        "available_at",
        "max_attempts",
        "attempts",
        "idempotency_key",
    ):
        op.drop_column("jobs", name)
