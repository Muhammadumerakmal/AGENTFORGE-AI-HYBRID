"""Store owner-bound text chunks with source character offsets.

Revision ID: 0002_document_chunks
Revises: 0001_initial
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_document_chunks"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id", "owner_id"], ["documents.id", "documents.owner_id"], ondelete="CASCADE"
        ),
        sa.UniqueConstraint("document_id", "ordinal"),
        sa.CheckConstraint("ordinal >= 0", name="ck_document_chunks_ordinal"),
        sa.CheckConstraint(
            "start_offset >= 0 AND end_offset > start_offset", name="ck_document_chunks_offsets"
        ),
    )
    op.create_index(
        "ix_document_chunks_owner_document", "document_chunks", ["owner_id", "document_id"]
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute('ALTER TABLE "document_chunks" ENABLE ROW LEVEL SECURITY')


def downgrade():
    op.drop_table("document_chunks")
