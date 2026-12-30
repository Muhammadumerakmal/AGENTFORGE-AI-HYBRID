"""Contract tests with simulated provider HTTP responses; not live integration."""

import asyncio
import json
from uuid import uuid4

import httpx
import pytest

from app.ingestion.providers import (
    EMBEDDING_DIMENSIONS,
    IndexedChunk,
    ProviderError,
    delete_document_vectors,
    embed_document,
    upsert_chunks,
)


def test_document_embedding_checks_tokens_and_requests_document_vectors():
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.path.endswith(":countTokens"):
            return httpx.Response(200, json={"totalTokens": 12})
        return httpx.Response(200, json={"embedding": {"values": [0.25] * EMBEDDING_DIMENSIONS}})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            assert len(await embed_document(client, "synthetic-key", "synthetic text")) == 768

    asyncio.run(run())
    assert len(requests) == 2
    payload = json.loads(requests[1].content)
    assert payload["taskType"] == "RETRIEVAL_DOCUMENT"
    assert payload["outputDimensionality"] == 768
    assert "synthetic-key" not in str(requests[1].url)


def test_document_embedding_rejects_oversized_token_count():
    async def run():
        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, json={"totalTokens": 2001})
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(ProviderError, match="embedding_input_too_long"):
                await embed_document(client, "synthetic-key", "synthetic text")

    asyncio.run(run())


def test_pinecone_upsert_uses_owner_namespace_and_minimal_metadata():
    owner, document, chunk = uuid4(), uuid4(), uuid4()

    def handler(request):
        payload = json.loads(request.content)
        assert payload["namespace"] == f"owner-{owner}"
        assert payload["vectors"][0]["id"] == str(chunk)
        assert payload["vectors"][0]["metadata"] == {
            "owner_id": str(owner),
            "document_id": str(document),
        }
        return httpx.Response(200, json={"upsertedCount": 1})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            count = await upsert_chunks(
                client,
                index_host="https://example.pinecone.io",
                api_key="synthetic-key",
                owner_id=owner,
                chunks=[IndexedChunk(chunk, document, [0.0] * 768)],
            )
            assert count == 1
            with pytest.raises(ValueError, match="Invalid Pinecone index host"):
                await upsert_chunks(
                    client,
                    index_host="https://attacker.example",
                    api_key="synthetic-key",
                    owner_id=owner,
                    chunks=[IndexedChunk(chunk, document, [0.0] * 768)],
                )

    asyncio.run(run())


@pytest.mark.parametrize(
    "response,expected", [(429, "provider_quota"), (503, "provider_unavailable")]
)
def test_provider_errors_are_sanitized(response, expected):
    async def run():
        transport = httpx.MockTransport(
            lambda request: httpx.Response(response, text="private diagnostic")
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(ProviderError) as error:
                await embed_document(client, "synthetic-key", "test")
            assert str(error.value) == expected

    asyncio.run(run())


def test_pinecone_timeout_is_sanitized():
    def handler(request):
        raise httpx.ReadTimeout("sensitive detail", request=request)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(ProviderError, match="provider_timeout"):
                await upsert_chunks(
                    client,
                    index_host="https://example.pinecone.io",
                    api_key="synthetic-key",
                    owner_id=uuid4(),
                    chunks=[IndexedChunk(uuid4(), uuid4(), [0.0] * 768)],
                )

    asyncio.run(run())


def test_pinecone_delete_is_scoped_to_owner_and_document():
    owner, document = uuid4(), uuid4()

    def handler(request):
        assert request.url.path == "/vectors/delete"
        payload = json.loads(request.content)
        assert payload["namespace"] == f"owner-{owner}"
        assert payload["filter"] == {
            "owner_id": {"$eq": str(owner)},
            "document_id": {"$eq": str(document)},
        }
        return httpx.Response(200, json={})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await delete_document_vectors(
                client,
                index_host="https://example.pinecone.io",
                api_key="synthetic-key",
                owner_id=owner,
                document_id=document,
            )

    asyncio.run(run())
