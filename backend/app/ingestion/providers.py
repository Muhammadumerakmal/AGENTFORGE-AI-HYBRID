"""Bounded provider adapters for ingestion. They do not schedule or run jobs."""

import math
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

import httpx

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768
MAX_EMBED_TOKENS = 2000
PINECONE_API_VERSION = "2026-10"


class ProviderError(Exception):
    """A sanitized provider failure suitable for mapping to a public error."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _vector(values: object) -> list[float]:
    if not isinstance(values, list) or len(values) != EMBEDDING_DIMENSIONS:
        raise ProviderError("invalid_embedding")
    if any(
        isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
        for v in values
    ):
        raise ProviderError("invalid_embedding")
    return [float(v) for v in values]


async def _post(client: httpx.AsyncClient, url: str, *, headers: dict, payload: dict) -> dict:
    try:
        response = await client.post(
            url, headers=headers, json=payload, timeout=15.0, follow_redirects=False
        )
        if response.status_code == 429:
            raise ProviderError("provider_quota")
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise ProviderError("provider_response")
        return body
    except httpx.TimeoutException:
        raise ProviderError("provider_timeout") from None
    except (httpx.HTTPError, ValueError):
        raise ProviderError("provider_unavailable") from None


async def embed_document(client: httpx.AsyncClient, api_key: str, text: str) -> list[float]:
    """Check token count and embed one document span; no credentials enter the URL."""
    if not api_key or not text.strip():
        raise ValueError("Missing embedding input or credentials")
    base = f"https://generativelanguage.googleapis.com/v1beta/models/{EMBEDDING_MODEL}"
    headers = {"x-goog-api-key": api_key}
    content = {"parts": [{"text": text}]}
    count = await _post(
        client, base + ":countTokens", headers=headers, payload={"contents": [content]}
    )
    tokens = count.get("totalTokens")
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 1:
        raise ProviderError("provider_response")
    if tokens > MAX_EMBED_TOKENS:
        raise ProviderError("embedding_input_too_long")
    result = await _post(
        client,
        base + ":embedContent",
        headers=headers,
        payload={
            "model": f"models/{EMBEDDING_MODEL}",
            "content": content,
            "taskType": "RETRIEVAL_DOCUMENT",
            "outputDimensionality": EMBEDDING_DIMENSIONS,
        },
    )
    embedding = result.get("embedding")
    return _vector(embedding.get("values") if isinstance(embedding, dict) else None)


@dataclass(frozen=True)
class IndexedChunk:
    chunk_id: UUID
    document_id: UUID
    values: list[float]


def _index_root(index_host: str) -> str:
    host = urlsplit(index_host)
    if (
        host.scheme != "https"
        or not host.hostname
        or not host.hostname.endswith(".pinecone.io")
        or host.username
        or host.password
        or host.port
        or host.path not in ("", "/")
        or host.query
        or host.fragment
    ):
        raise ValueError("Invalid Pinecone index host")
    return index_host.rstrip("/")


async def upsert_chunks(
    client: httpx.AsyncClient,
    *,
    index_host: str,
    api_key: str,
    owner_id: UUID,
    chunks: list[IndexedChunk],
) -> int:
    """Upsert a bounded batch in a server-derived owner namespace.

    Caller must authorize each chunk against PostgreSQL before calling this function.
    A successful upsert is not proof that records are query-visible yet.
    """
    root = _index_root(index_host)
    if not api_key or not isinstance(owner_id, UUID) or not 1 <= len(chunks) <= 100:
        raise ValueError("Invalid Pinecone upsert input")
    vectors = [
        {
            "id": str(c.chunk_id),
            "values": _vector(c.values),
            "metadata": {"document_id": str(c.document_id), "owner_id": str(owner_id)},
        }
        for c in chunks
    ]
    result = await _post(
        client,
        root + "/vectors/upsert",
        headers={"Api-Key": api_key, "X-Pinecone-Api-Version": PINECONE_API_VERSION},
        payload={"namespace": f"owner-{owner_id}", "vectors": vectors},
    )
    count = result.get("upsertedCount")
    if isinstance(count, bool) or not isinstance(count, int) or count != len(chunks):
        raise ProviderError("provider_response")
    return count


async def delete_document_vectors(
    client: httpx.AsyncClient,
    *,
    index_host: str,
    api_key: str,
    owner_id: UUID,
    document_id: UUID,
) -> None:
    """Request deletion of one owner's document vectors; visibility may lag.

    The caller must authorize the owner/document association and reconcile
    eventual consistency and any racing workers before declaring deletion done.
    """
    root = _index_root(index_host)
    if not api_key or not isinstance(owner_id, UUID) or not isinstance(document_id, UUID):
        raise ValueError("Invalid Pinecone deletion input")
    await _post(
        client,
        root + "/vectors/delete",
        headers={"Api-Key": api_key, "X-Pinecone-Api-Version": PINECONE_API_VERSION},
        payload={
            "namespace": f"owner-{owner_id}",
            "filter": {
                "document_id": {"$eq": str(document_id)},
                "owner_id": {"$eq": str(owner_id)},
            },
        },
    )
