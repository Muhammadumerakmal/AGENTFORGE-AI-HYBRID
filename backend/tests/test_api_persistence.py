"""HTTP integration with real JWT verification and a real test database.

Set TEST_DATABASE_URL to exercise a dedicated PostgreSQL test instance.
"""

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_settings
from app.config import Settings
from app.db.models import Conversation, DeletionTask, Document, DocumentChunk, Job, Message, now
from app.db.session import get_db
from app.ingestion.chunks import ChunkConflict, persist_document_chunks
from app.ingestion.jobs import LeaseLost, claim_next, fail_lease
from app.main import app
from app.retention import ExternalDeletionError, expire_records, retry_external_deletions


@pytest.fixture
def system(monkeypatch):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    jwk["kid"] = "test-key"
    issuer = "https://example.test/auth/v1"
    user_a, user_b = uuid4(), uuid4()
    database_url = os.getenv("TEST_DATABASE_URL")
    path = None
    admin_engine = None
    schema = None
    if database_url:
        parsed = make_url(database_url)
        if parsed.get_backend_name() != "postgresql":
            raise ValueError("TEST_DATABASE_URL must point to a dedicated PostgreSQL test database")
        schema = f"test_{uuid4().hex}"
        admin_engine = create_engine(database_url, isolation_level="AUTOCOMMIT")
        with admin_engine.connect() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        url = parsed.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(
            hide_password=False
        )
    else:
        folder = Path(".test-data")
        folder.mkdir(exist_ok=True)
        path = (folder / f"{uuid4()}.sqlite").resolve()
        url = f"sqlite:///{path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATABASE_DIRECT_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(url, connect_args={"check_same_thread": False} if path else {})

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        if path:
            connection.execute("PRAGMA foreign_keys=ON")

    def database():
        with Session(engine) as session:
            yield session

    original_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"keys": [jwk]}))
    monkeypatch.setattr(
        "app.auth.dependencies.httpx.AsyncClient",
        lambda **kwargs: original_client(transport=transport),
    )
    app.dependency_overrides[get_db] = database
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        supabase_url="https://example.test",
        supabase_jwks_url="https://example.test/jwks",
    )

    def token(subject=user_a, **overrides):
        claims = {
            "sub": str(subject),
            "iss": issuer,
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int(time.time()) + 60,
        }
        claims.update(overrides)
        return jwt.encode(claims, private, algorithm="RS256", headers={"kid": "test-key"})

    with TestClient(app) as client:
        yield client, token, user_a, user_b, engine, url
    app.dependency_overrides.clear()
    engine.dispose()
    if path:
        path.unlink(missing_ok=True)
    if admin_engine and schema:
        with admin_engine.connect() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin_engine.dispose()


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_postgres_atomic_claim_expiration_fencing_and_retry(system):
    client, token, user_a, _, engine, _ = system
    if engine.dialect.name != "postgresql":
        pytest.skip("Atomic worker claims require real PostgreSQL")
    document = client.post(
        "/v1/documents", json={"filename": "queue.txt"}, headers=bearer(token())
    ).json()
    with Session(engine) as session:
        job = Job(
            document_id=UUID(document["id"]),
            owner_id=user_a,
            idempotency_key="synthetic-queue-key",
            max_attempts=2,
        )
        session.add(job)
        session.commit()
        job_id = job.id

    def claim():
        with Session(engine) as session:
            return claim_next(session, lease_seconds=120)

    with ThreadPoolExecutor(max_workers=2) as executor:
        claims = list(executor.map(lambda _: claim(), range(2)))
    active = [lease for lease in claims if lease is not None]
    assert len(active) == 1
    first = active[0]
    with Session(engine) as session:
        job = session.get(Job, job_id)
        job.lease_expires_at = now() - timedelta(seconds=1)
        session.commit()
    second = claim()
    assert second and second.attempts == 2 and second.token != first.token
    with Session(engine) as session, pytest.raises(LeaseLost):
        fail_lease(session, first, code="provider_timeout", retryable=True)
    with Session(engine) as session:
        assert fail_lease(session, second, code="provider_timeout", retryable=True) == "failed"
    with Session(engine) as session:
        assert session.get(Job, job_id).failure_code == "provider_timeout"


def test_postgres_retry_backoff_and_terminal_failure(system):
    client, token, user_a, _, engine, _ = system
    if engine.dialect.name != "postgresql":
        pytest.skip("Atomic worker claims require real PostgreSQL")
    document = client.post(
        "/v1/documents", json={"filename": "retry.txt"}, headers=bearer(token())
    ).json()
    with Session(engine) as session:
        job = Job(document_id=UUID(document["id"]), owner_id=user_a, max_attempts=2)
        session.add(job)
        session.commit()
        job_id = job.id
    with Session(engine) as session:
        first = claim_next(session)
    with Session(engine) as session:
        assert fail_lease(session, first, code="provider_timeout", retryable=True) == "queued"
    with Session(engine) as session:
        assert claim_next(session) is None
    with Session(engine) as session:
        session.get(Job, job_id).available_at = now() - timedelta(seconds=1)
        session.commit()
    with Session(engine) as session:
        second = claim_next(session)
    assert second.attempts == 2
    with Session(engine) as session:
        assert fail_lease(session, second, code="invalid_document", retryable=False) == "failed"


def test_postgres_job_idempotency_keys_are_owner_scoped(system):
    client, token, user_a, user_b, engine, _ = system
    if engine.dialect.name != "postgresql":
        pytest.skip("Idempotency constraint requires PostgreSQL integration")
    a1 = client.post(
        "/v1/documents", json={"filename": "one.txt"}, headers=bearer(token(user_a))
    ).json()["id"]
    a2 = client.post(
        "/v1/documents", json={"filename": "two.txt"}, headers=bearer(token(user_a))
    ).json()["id"]
    b1 = client.post(
        "/v1/documents", json={"filename": "three.txt"}, headers=bearer(token(user_b))
    ).json()["id"]
    with Session(engine) as session:
        session.add(Job(document_id=UUID(a1), owner_id=user_a, idempotency_key="repeat"))
        session.commit()
        session.add(Job(document_id=UUID(a2), owner_id=user_a, idempotency_key="repeat"))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(Job(document_id=UUID(b1), owner_id=user_b, idempotency_key="repeat"))
        session.commit()


def test_owned_chunk_persistence_is_atomic_and_idempotent(system):
    client, token, user_a, user_b, engine, _ = system
    doc_id = UUID(
        client.post(
            "/v1/documents", json={"filename": "evidence.txt"}, headers=bearer(token(user_a))
        ).json()["id"]
    )
    data = ("Synthetic evidence. " * 100).encode()
    with Session(engine) as session:
        created = persist_document_chunks(
            session, owner_id=user_a, document_id=doc_id, filename="evidence.txt", data=data
        )
        ids = [chunk.id for chunk in created]
        session.commit()
    with Session(engine) as session:
        replay = persist_document_chunks(
            session, owner_id=user_a, document_id=doc_id, filename="evidence.txt", data=data
        )
        assert [chunk.id for chunk in replay] == ids
        assert replay[0].content == data.decode()[replay[0].start_offset : replay[0].end_offset]
        with pytest.raises(LookupError):
            persist_document_chunks(
                session, owner_id=user_b, document_id=doc_id, filename="evidence.txt", data=data
            )
        with pytest.raises(ChunkConflict):
            persist_document_chunks(
                session,
                owner_id=user_a,
                document_id=doc_id,
                filename="evidence.txt",
                data=b"different",
            )
        session.rollback()
        assert len(
            list(session.scalars(select(DocumentChunk).where(DocumentChunk.document_id == doc_id)))
        ) == len(ids)


def test_chunk_persistence_owner_constraint_and_delete_cascade(system):
    client, token, user_a, user_b, engine, url = system
    doc_id = UUID(
        client.post(
            "/v1/documents", json={"filename": "a.txt"}, headers=bearer(token(user_a))
        ).json()["id"]
    )
    chunk_id = uuid4()
    with Session(engine) as session:
        session.add(
            DocumentChunk(
                id=chunk_id,
                document_id=doc_id,
                owner_id=user_a,
                ordinal=0,
                content="synthetic evidence",
                start_offset=0,
                end_offset=18,
                content_hash="a" * 64,
            )
        )
        session.commit()

    reopened = create_engine(url)
    with Session(reopened) as session:
        saved = session.get(DocumentChunk, chunk_id)
        assert saved.owner_id == user_a
        assert saved.content == "synthetic evidence"
        assert (saved.start_offset, saved.end_offset) == (0, 18)
    reopened.dispose()

    with Session(engine) as session:
        session.add(
            DocumentChunk(
                document_id=doc_id,
                owner_id=user_b,
                ordinal=1,
                content="not permitted",
                start_offset=0,
                end_offset=13,
                content_hash="b" * 64,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(
            DocumentChunk(
                document_id=doc_id,
                owner_id=user_a,
                ordinal=0,
                content="duplicate",
                start_offset=0,
                end_offset=9,
                content_hash="c" * 64,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
    assert (
        client.delete(f"/v1/documents/{doc_id}", headers=bearer(token(user_a))).status_code == 204
    )
    with Session(engine) as session:
        assert session.get(DocumentChunk, chunk_id) is None


def test_protected_route_validates_signature_claims_and_missing_auth(system):
    client, token, user_a, _, _, _ = system
    assert client.get("/v1/me").status_code == 401
    assert client.get("/v1/me", headers=bearer("not-a-jwt")).status_code == 401
    assert client.get("/v1/me", headers=bearer(token())).json() == {"user_id": str(user_a)}
    for claims in (
        {"exp": int(time.time()) - 30},
        {"iss": "https://wrong.test"},
        {"aud": "wrong"},
        {"role": "anon"},
    ):
        assert client.get("/v1/me", headers=bearer(token(**claims))).status_code == 401
    attacker = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    invalid = jwt.encode(
        {
            "sub": str(user_a),
            "iss": "https://example.test/auth/v1",
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int(time.time()) + 60,
        },
        attacker,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )
    assert client.get("/v1/me", headers=bearer(invalid)).status_code == 401


def test_owner_isolation_and_persistence_across_connections(system):
    client, token, user_a, user_b, engine, url = system
    a, b = bearer(token(user_a)), bearer(token(user_b))
    document = client.post("/v1/documents", json={"filename": "private.txt"}, headers=a).json()
    doc_id = document["id"]
    assert client.get(f"/v1/documents/{doc_id}", headers=a).status_code == 200
    assert client.get(f"/v1/documents/{doc_id}", headers=b).status_code == 404
    assert client.delete(f"/v1/documents/{doc_id}", headers=b).status_code == 404
    assert client.get("/v1/documents", headers=b).json() == []
    assert (
        client.post(
            "/v1/documents", json={"filename": "x.txt", "owner_id": str(user_b)}, headers=a
        ).status_code
        == 422
    )
    conversation = client.post("/v1/conversations", json={"title": "Private"}, headers=a).json()[
        "id"
    ]
    assert (
        client.post(
            f"/v1/conversations/{conversation}/messages", json={"content": "secret"}, headers=a
        ).status_code
        == 201
    )
    assert client.get(f"/v1/conversations/{conversation}/messages", headers=b).status_code == 404
    assert client.delete(f"/v1/conversations/{conversation}", headers=b).status_code == 404
    assert (
        client.get(f"/v1/conversations/{conversation}/messages", headers=a).json()[0]["content"]
        == "secret"
    )
    with Session(engine) as session:
        job = Job(document_id=UUID(doc_id), owner_id=user_a)
        session.add(job)
        session.commit()
        job_id = job.id
    assert client.get(f"/v1/jobs/{job_id}", headers=b).status_code == 404
    assert client.get(f"/v1/jobs/{job_id}", headers=a).status_code == 200
    reopened = create_engine(url)
    with Session(reopened) as session:
        assert session.get(Document, UUID(doc_id)).filename == "private.txt"
    reopened.dispose()
    with TestClient(app) as restarted_client:
        assert restarted_client.get(f"/v1/documents/{doc_id}", headers=a).status_code == 200
    assert client.delete(f"/v1/documents/{doc_id}", headers=a).status_code == 204
    assert client.get(f"/v1/documents/{doc_id}", headers=a).status_code == 404


def test_delete_reports_pending_external_cleanup_without_leaking_to_another_user(system):
    client, token, user_a, user_b, engine, _ = system
    a, b = bearer(token(user_a)), bearer(token(user_b))
    doc_id = client.post("/v1/documents", json={"filename": "a.txt"}, headers=a).json()["id"]
    with Session(engine) as session:
        doc = session.get(Document, UUID(doc_id))
        doc.status = "completed"
        doc.storage_key = "opaque-private-key"
        session.commit()
    response = client.delete(f"/v1/documents/{doc_id}", headers=a)
    assert response.status_code == 202
    assert response.json()["status"] == "external_deletion_pending"
    assert client.get(f"/v1/deletions/{doc_id}", headers=a).status_code == 200
    assert client.get(f"/v1/deletions/{doc_id}", headers=b).status_code == 404


def test_retention_and_retry_after_external_failure(system):
    client, token, user_a, _, engine, _ = system
    document = client.post(
        "/v1/documents", json={"filename": "expired.txt"}, headers=bearer(token())
    ).json()
    conversation = client.post(
        "/v1/conversations", json={"title": "expired"}, headers=bearer(token())
    ).json()["id"]
    assert (
        client.post(
            f"/v1/conversations/{conversation}/messages",
            json={"content": "expire with conversation"},
            headers=bearer(token()),
        ).status_code
        == 201
    )
    with Session(engine) as session:
        doc = session.get(Document, UUID(document["id"]))
        doc.created_at = now() - timedelta(days=91)
        doc.expires_at = now() - timedelta(seconds=1)
        doc.storage_key = "private-object-key"
        doc.status = "completed"
        conv = session.get(Conversation, UUID(conversation))
        conv.created_at = now() - timedelta(days=91)
        conv.expires_at = now() - timedelta(seconds=1)
        session.commit()
    assert client.get(f"/v1/documents/{document['id']}", headers=bearer(token())).status_code == 404
    assert (
        client.get(f"/v1/conversations/{conversation}", headers=bearer(token())).status_code == 404
    )

    class Adapter:
        fail = True
        object_calls = 0

        def delete_object(self, key):
            self.object_calls += 1
            assert key == "private-object-key"

        def delete_vectors(self, owner_id, document_id):
            assert owner_id == str(user_a)
            if self.fail:
                raise ExternalDeletionError()

    adapter = Adapter()
    with Session(engine) as session:
        assert expire_records(session) == 2
        assert session.scalar(select(Message)) is None
        assert retry_external_deletions(session, adapter) == 0
        task = session.scalar(select(DeletionTask))
        assert task.object_deleted and not task.vectors_deleted
        adapter.fail = False
        assert retry_external_deletions(session, adapter) == 1
        assert session.scalar(select(DeletionTask)) is None
        assert retry_external_deletions(session, adapter) == 0
        assert adapter.object_calls == 1
