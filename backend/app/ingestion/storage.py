"""Server-only private Supabase Storage adapter; not connected to upload routes."""

import re
from hashlib import sha256
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from storage3.exceptions import StorageException
from supabase import Client, ClientOptions, create_client

from app.ingestion.text import extract_text


class StorageError(Exception):
    """Sanitized storage error; provider responses are never exposed."""


def make_storage_client(project_url: str, secret_key: str) -> Client:
    """Create a bounded server-side SDK client; secret keys bypass provider RLS."""
    parsed = urlsplit(project_url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.hostname.endswith(".supabase.co")
        or parsed.username
        or parsed.password
        or parsed.port
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or not secret_key
    ):
        raise ValueError("Invalid Supabase storage configuration")
    return create_client(
        project_url,
        secret_key,
        options=ClientOptions(
            auto_refresh_token=False, persist_session=False, storage_client_timeout=15
        ),
    )


def object_key(owner_id: UUID, document_id: UUID, data: bytes) -> str:
    if not isinstance(owner_id, UUID) or not isinstance(document_id, UUID):
        raise TypeError("Invalid document identity")
    return f"{owner_id}/{document_id}/{sha256(data).hexdigest()}.txt"


class PrivateStorage:
    """Caller must authorize the document owner before every operation."""

    def __init__(self, client: Client, bucket: str):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", bucket):
            raise ValueError("Invalid storage bucket")
        self.client = client
        self.bucket = bucket

    def _bucket(self):
        try:
            metadata = self.client.storage.get_bucket(self.bucket)
            if metadata.public is not False:
                raise StorageError("Storage bucket is not private")
            return self.client.storage.from_(self.bucket)
        except (StorageException, httpx.HTTPError):
            raise StorageError("Storage unavailable") from None

    def upload(self, owner_id: UUID, document_id: UUID, filename: str, data: bytes) -> str:
        extract_text(data, filename)
        key = object_key(owner_id, document_id, data)
        try:
            self._bucket().upload(
                key,
                data,
                file_options={"content-type": "text/plain; charset=utf-8", "upsert": "true"},
            )
        except (StorageException, httpx.HTTPError):
            raise StorageError("Storage unavailable") from None
        return key

    def _validate_key(self, owner_id: UUID, document_id: UUID, key: str) -> None:
        if not isinstance(owner_id, UUID) or not isinstance(document_id, UUID):
            raise TypeError("Invalid document identity")
        prefix = f"{owner_id}/{document_id}/"
        if not key.startswith(prefix) or not re.fullmatch(r"[a-f0-9]{64}\.txt", key[len(prefix) :]):
            raise ValueError("Invalid document object key")

    def download(self, owner_id: UUID, document_id: UUID, key: str) -> bytes:
        self._validate_key(owner_id, document_id, key)
        try:
            data = self._bucket().download(key)
        except (StorageException, httpx.HTTPError):
            raise StorageError("Storage unavailable") from None
        extract_text(data, "document.txt")
        if object_key(owner_id, document_id, data) != key:
            raise StorageError("Stored document integrity check failed")
        return data

    def delete(self, owner_id: UUID, document_id: UUID, key: str) -> None:
        self._validate_key(owner_id, document_id, key)
        try:
            self._bucket().remove([key])
        except (StorageException, httpx.HTTPError):
            raise StorageError("Storage unavailable") from None
