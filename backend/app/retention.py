"""Deletion queue: erase local content first, retain retry state for external copies."""

from datetime import datetime
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Conversation, DeletionTask, Document, Job, Message, now


class ExternalDeletionError(Exception):
    """External cleanup failed and must be retried."""


class ExternalDeletion(Protocol):
    def delete_object(self, key: str) -> None: ...
    def delete_vectors(self, owner_id: str, document_id: str) -> None: ...


def remove_document(db: Session, document: Document) -> bool:
    """Queue external cleanup in the same transaction that removes the database row."""
    external_pending = document.storage_key is not None or document.status != "awaiting_upload"
    if external_pending:
        db.add(
            DeletionTask(
                document_id=document.id,
                owner_id=document.owner_id,
                storage_key=document.storage_key,
                object_deleted=document.storage_key is None,
                vectors_deleted=document.status == "awaiting_upload",
            )
        )
    db.delete(document)
    return external_pending


def expire_records(db: Session, cutoff: datetime | None = None) -> int:
    cutoff = cutoff or now()
    documents = list(
        db.scalars(
            select(Document).where(Document.expires_at <= cutoff).with_for_update(skip_locked=True)
        )
    )
    for document in documents:
        remove_document(db, document)
    result = db.execute(delete(Message).where(Message.expires_at <= cutoff))
    jobs = db.execute(delete(Job).where(Job.expires_at <= cutoff))
    conversations = db.execute(delete(Conversation).where(Conversation.expires_at <= cutoff))
    db.commit()
    return len(documents) + result.rowcount + jobs.rowcount + conversations.rowcount


def retry_external_deletions(db: Session, adapter: ExternalDeletion) -> int:
    """Retry each idempotent external operation; keep the marker until both succeed."""
    completed = 0
    for task in list(db.scalars(select(DeletionTask).order_by(DeletionTask.created_at))):
        try:
            task.attempts += 1
            if not task.object_deleted:
                assert task.storage_key is not None
                adapter.delete_object(task.storage_key)
                task.object_deleted = True
                db.commit()
            if not task.vectors_deleted:
                adapter.delete_vectors(str(task.owner_id), str(task.document_id))
                task.vectors_deleted = True
                db.commit()
            db.delete(task)
            db.commit()
            completed += 1
        except ExternalDeletionError:
            # No external error messages or sensitive content are persisted.
            db.commit()
    return completed
