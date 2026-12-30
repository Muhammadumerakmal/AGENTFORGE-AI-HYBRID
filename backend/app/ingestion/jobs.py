"""PostgreSQL-backed lease primitives; a separately operated worker is required.

Each public operation owns its transaction. Worker leases are fenced by a random
token; external side effects additionally need their own reconciliation protocol.
"""

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.db.models import Document, Job, now


@dataclass(frozen=True)
class Lease:
    job_id: UUID
    document_id: UUID
    owner_id: UUID
    token: UUID
    attempts: int


class LeaseLost(Exception):
    """The worker no longer owns an unexpired lease."""


def _require_postgres(db: Session) -> None:
    if db.get_bind().dialect.name != "postgresql":
        raise RuntimeError("Concurrent job claiming requires PostgreSQL")


def claim_next(db: Session, *, lease_seconds: int = 120) -> Lease | None:
    """Claim one eligible row atomically; call with a fresh Session."""
    _require_postgres(db)
    if not 1 <= lease_seconds <= 900:
        raise ValueError("Invalid lease duration")
    with db.begin():
        moment = now()
        eligible = or_(
            and_(
                Job.state == "queued", or_(Job.available_at.is_(None), Job.available_at <= moment)
            ),
            and_(Job.state == "processing", Job.lease_expires_at <= moment),
        )
        job = db.scalar(
            select(Job)
            .join(Document, and_(Document.id == Job.document_id, Document.owner_id == Job.owner_id))
            .where(eligible, Job.expires_at > moment, Document.expires_at > moment)
            .order_by(Job.created_at, Job.id)
            .with_for_update(skip_locked=True, of=Job)
            .limit(1)
        )
        if job is None:
            return None
        document = db.get(Document, job.document_id)
        if job.attempts >= job.max_attempts:
            job.state, job.failure_code = "failed", "attempt_limit"
            job.lease_token = job.lease_expires_at = None
            document.status = "failed"
            return None
        job.state = "processing"
        job.attempts += 1
        job.lease_token = uuid4()
        job.lease_expires_at = moment + timedelta(seconds=lease_seconds)
        job.failure_code = None
        document.status = "processing"
        return Lease(job.id, job.document_id, job.owner_id, job.lease_token, job.attempts)


def _locked_lease(db: Session, lease: Lease) -> Job:
    moment = now()
    job = db.scalar(
        select(Job)
        .where(
            Job.id == lease.job_id,
            Job.owner_id == lease.owner_id,
            Job.document_id == lease.document_id,
            Job.state == "processing",
            Job.lease_token == lease.token,
            Job.lease_expires_at > moment,
        )
        .with_for_update()
    )
    if job is None:
        raise LeaseLost("Job lease expired or was replaced")
    return job


def fail_lease(db: Session, lease: Lease, *, code: str, retryable: bool) -> str:
    """Schedule bounded exponential retry or mark a sanitized terminal failure."""
    _require_postgres(db)
    allowed = {
        "storage_unavailable",
        "provider_timeout",
        "provider_quota",
        "provider_unavailable",
        "invalid_document",
        "index_verification_failed",
    }
    if code not in allowed:
        raise ValueError("Unrecognized failure code")
    with db.begin():
        job = _locked_lease(db, lease)
        document = db.get(Document, job.document_id)
        job.failure_code = code
        job.lease_token = job.lease_expires_at = None
        if retryable and job.attempts < job.max_attempts:
            job.state = "queued"
            job.available_at = now() + timedelta(seconds=min(300, 2**job.attempts * 5))
            document.status = "queued"
        else:
            job.state = "failed"
            document.status = "failed"
        return job.state
