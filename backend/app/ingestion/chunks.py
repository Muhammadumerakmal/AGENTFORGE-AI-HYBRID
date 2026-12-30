"""Prepare and persist owned text spans inside the caller's transaction."""

from hashlib import sha256
from uuid import UUID, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Document, DocumentChunk, now
from app.ingestion.text import chunk_text, extract_text


class ChunkConflict(Exception):
    """The existing chunks differ from a replay of the same document."""


def persist_document_chunks(
    db: Session, *, owner_id: UUID, document_id: UUID, filename: str, data: bytes
) -> list[DocumentChunk]:
    """Persist deterministic chunks, or verify an exact replay.

    The caller owns the transaction and must commit or roll back. This helper does
    not upload files, schedule work, embed text, or index vectors.
    """
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == owner_id,
            Document.expires_at > now(),
        )
    )
    if document is None:
        raise LookupError("Document not found")
    if filename != document.filename:
        raise ValueError("Filename does not match document")
    spans = chunk_text(extract_text(data, filename))
    expected = [
        DocumentChunk(
            id=uuid5(document_id, f"chunk-v1:{ordinal}"),
            document_id=document_id,
            owner_id=owner_id,
            ordinal=ordinal,
            content=span.text,
            start_offset=span.start,
            end_offset=span.end,
            content_hash=sha256(span.text.encode("utf-8")).hexdigest(),
        )
        for ordinal, span in enumerate(spans)
    ]
    existing = list(
        db.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id, DocumentChunk.owner_id == owner_id)
            .order_by(DocumentChunk.ordinal)
        )
    )
    if existing:
        fields = ("id", "ordinal", "content", "start_offset", "end_offset", "content_hash")
        if len(existing) != len(expected) or any(
            any(getattr(actual, field) != getattr(wanted, field) for field in fields)
            for actual, wanted in zip(existing, expected, strict=True)
        ):
            raise ChunkConflict("Document chunks do not match the existing version")
        return existing
    db.add_all(expected)
    db.flush()
    return expected
