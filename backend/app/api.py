"""Authenticated API: all ownership derives from the verified principal."""

from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.auth.dependencies import current_user
from app.auth.verification import Principal
from app.db.models import Conversation, DeletionTask, Document, Job, Message, User, now
from app.db.session import get_db
from app.retention import remove_document

router = APIRouter(prefix="/v1")
auth_dependency = Depends(current_user)
database_dependency = Depends(get_db)


class DocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=255)


class ConversationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)


class MessageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=10000)


def ensure_user(db: Session, principal: Principal) -> None:
    dialect = db.get_bind().dialect.name
    if dialect in {"postgresql", "sqlite"}:
        insert = postgres_insert if dialect == "postgresql" else sqlite_insert
        db.execute(
            insert(User)
            .values(id=principal.subject, created_at=now())
            .on_conflict_do_nothing(index_elements=[User.id])
        )
    elif db.get(User, principal.subject) is None:
        db.add(User(id=principal.subject))
        db.flush()


def owned(db: Session, model, record_id: UUID, principal: Principal):
    item = db.scalar(
        select(model).where(
            model.id == record_id, model.owner_id == principal.subject, model.expires_at > now()
        )
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    return item


@router.get("/me")
def me(principal: Principal = auth_dependency):
    return {"user_id": str(principal.subject)}


@router.post("/documents", status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentInput,
    principal: Principal = auth_dependency,
    db: Session = database_dependency,
):
    ensure_user(db, principal)
    created = now()
    document = Document(
        owner_id=principal.subject,
        filename=payload.filename,
        created_at=created,
        expires_at=created + timedelta(days=90),
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return {
        "id": document.id,
        "filename": document.filename,
        "status": document.status,
        "expires_at": document.expires_at,
    }


@router.get("/documents")
def list_documents(principal: Principal = auth_dependency, db: Session = database_dependency):
    docs = db.scalars(
        select(Document)
        .where(Document.owner_id == principal.subject, Document.expires_at > now())
        .order_by(Document.created_at.desc())
        .limit(100)
    )
    return [
        {"id": d.id, "filename": d.filename, "status": d.status, "expires_at": d.expires_at}
        for d in docs
    ]


@router.get("/documents/{document_id}")
def get_document(
    document_id: UUID, principal: Principal = auth_dependency, db: Session = database_dependency
):
    d = owned(db, Document, document_id, principal)
    return {"id": d.id, "filename": d.filename, "status": d.status, "expires_at": d.expires_at}


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: UUID, principal: Principal = auth_dependency, db: Session = database_dependency
):
    document = owned(db, Document, document_id, principal)
    external_pending = remove_document(db, document)
    db.commit()
    if external_pending:
        return JSONResponse(
            status_code=202,
            content={"status": "external_deletion_pending", "document_id": str(document_id)},
        )


@router.get("/deletions/{document_id}")
def deletion_status(
    document_id: UUID,
    principal: Principal = auth_dependency,
    db: Session = database_dependency,
):
    task = db.scalar(
        select(DeletionTask).where(
            DeletionTask.document_id == document_id, DeletionTask.owner_id == principal.subject
        )
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    return {
        "status": "external_deletion_pending",
        "object_deleted": task.object_deleted,
        "vectors_deleted": task.vectors_deleted,
    }


@router.post("/conversations", status_code=201)
def create_conversation(
    payload: ConversationInput,
    principal: Principal = auth_dependency,
    db: Session = database_dependency,
):
    ensure_user(db, principal)
    created = now()
    conversation = Conversation(
        owner_id=principal.subject,
        title=payload.title,
        created_at=created,
        expires_at=created + timedelta(days=90),
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return {
        "id": conversation.id,
        "title": conversation.title,
        "expires_at": conversation.expires_at,
    }


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: UUID,
    principal: Principal = auth_dependency,
    db: Session = database_dependency,
):
    c = owned(db, Conversation, conversation_id, principal)
    return {"id": c.id, "title": c.title, "expires_at": c.expires_at}


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: UUID,
    principal: Principal = auth_dependency,
    db: Session = database_dependency,
):
    db.delete(owned(db, Conversation, conversation_id, principal))
    db.commit()


@router.post("/conversations/{conversation_id}/messages", status_code=201)
def create_message(
    conversation_id: UUID,
    payload: MessageInput,
    principal: Principal = auth_dependency,
    db: Session = database_dependency,
):
    owned(db, Conversation, conversation_id, principal)
    created = now()
    message = Message(
        conversation_id=conversation_id,
        owner_id=principal.subject,
        role="user",
        content=payload.content,
        created_at=created,
        expires_at=created + timedelta(days=90),
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return {"id": message.id, "role": message.role, "content": message.content}


@router.get("/conversations/{conversation_id}/messages")
def list_messages(
    conversation_id: UUID,
    principal: Principal = auth_dependency,
    db: Session = database_dependency,
):
    owned(db, Conversation, conversation_id, principal)
    messages = db.scalars(
        select(Message)
        .where(
            Message.owner_id == principal.subject,
            Message.conversation_id == conversation_id,
            Message.expires_at > now(),
        )
        .order_by(Message.created_at)
        .limit(100)
    )
    return [{"id": m.id, "role": m.role, "content": m.content} for m in messages]


@router.get("/jobs/{job_id}")
def get_job(
    job_id: UUID, principal: Principal = auth_dependency, db: Session = database_dependency
):
    job = owned(db, Job, job_id, principal)
    owned(db, Document, job.document_id, principal)
    return {"id": job.id, "document_id": job.document_id, "state": job.state}
