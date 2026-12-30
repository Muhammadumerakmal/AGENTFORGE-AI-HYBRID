# Architecture and Implementation Plan

Status: proposed architecture, 2026-12-29. Source: [SPEC.md](SPEC.md). The choices below are implementation proposals, not claims of deployed services. Personal/non-commercial use, free-only budget and 90-day retention are confirmed; provider availability and enforcement remain production gates.

## Architecture

```mermaid
flowchart LR
  U[Browser] --> F[Next.js on Vercel]
  F -->|authenticated HTTPS| B[FastAPI on Vercel]
  B --> A[Authentication and authorization]
  B --> P[(Postgres: metadata, chunks, jobs, lexical search)]
  B --> S[(Private object storage)]
  B --> V[(Pinecone vectors)]
  B --> G[Gemini embeddings and generation]
  B --> L[LangGraph bounded workflow]
  L --> M[Allowlisted MCP service]
  L --> T[LangSmith redacted traces]
  E[Offline RAGAS evaluation] --> B
```

Use separate Vercel projects for `frontend/` and `backend/`. Supabase Auth and Neon PostgreSQL are selected; Supabase private storage is the proposed object store. The free plan and data region require live verification. Browser sessions must be verified server-side; the Gemini API key is only a provider credential. Use per-user authorization in every data access path. Never send provider credentials to the browser. Put source files in `backend/app/` and `frontend/src/`, tests in each component's `tests/`, evaluation fixtures in `evals/`, and deployment settings with each application. Python uses uv; Docker is excluded.

## Persistence and ingestion

Proposed schema: `documents(id, owner_id, storage_key, filename, status, error_code, created_at)`, `chunks(id, document_id, ordinal, text, location, content_hash)`, `jobs(id, document_id, state, attempts, lease_until, idempotency_key)`, and `evaluation_runs(id, dataset_version, config_version, status, metrics_ref)`. Foreign keys and unique `(document_id, ordinal)` enforce integrity. All user-facing lookups filter by verified `owner_id`. Separate database roles and row-level policies provide defense in depth; privileged background workers must still check ownership.

Start with UTF-8 plain text, capped at 1 MB as a proposed default; reject everything else until explicitly supported. Store the object privately, create an idempotent job, and persist queued/processing/completed/failed transitions. A durable queue or workflow must invoke bounded, idempotent ingestion steps, with leases, retry limits and dead-letter handling; its Hobby availability, Python interoperability and costs are a deployment gate. Do not rely on `waitUntil`, local disk or a client remaining connected. Upload authorization and orphan cleanup must be transactional or compensating. Split text into overlapping chunks with stable IDs and line or character offsets; embed and upsert, then mark completion only after all chunks are durable. A reconciler must detect expired leases and partial failures.

## Retrieval and agent

Use a Pinecone index with dimension and similarity metric matched to the selected Gemini embedding model; configure model and dimension explicitly and verify compatibility before index creation. Derive a namespace from the authenticated owner on the server, never from a caller-provided namespace. Use Postgres full-text search for lexical candidates and Pinecone dense search for semantic candidates; union by chunk ID and use reciprocal-rank fusion. Recheck ownership when fetching chunk contents. Apply a documented lexical-overlap reranker as an initial deterministic baseline, with bounded candidate counts and context size; improve only after evaluation. Index and model versions must be stored to support controlled reindexing.

LangGraph states: validate request -> retrieve -> rerank -> generate -> verify -> answer or abstain. State includes request ID, authorized principal, document IDs, remaining steps, deadline and evidence references. Each node checks deadline and a hard step budget; no infinite retry loops. Verification checks citation IDs and unsupported claims; uncertain results abstain. Treat documents and tool results as untrusted text. MCP access is disabled by default until an actual read-only use case is chosen; when configured, allowlist server and tool, validate schema, apply deadline and size limits, and propagate sanitized failures. A fake MCP server supports offline integration tests; it is not evidence of production integration.

## API and security

All `/v1` routes require a verified session; `/health` returns liveness only. Proposed routes: `POST /v1/documents` (multipart upload, returns document ID and job state), `GET /v1/documents/{id}` (owner-scoped status), `POST /v1/questions` (question and optional authorized document IDs; returns answer, citations and request ID), and `POST /v1/evaluations` / `GET /v1/evaluations/{id}` (operator only). Return a stable `{code, message, request_id}` error envelope; use 400/413/415 for invalid uploads, 401/403 for authentication/authorization, 404 for inaccessible documents, 429 for quotas, 502/503 for upstream failures and 504 for deadlines. Exact status mapping and rate limits must be tested. Keep CORS restricted to configured origins, enforce request limits and avoid sensitive content in errors and logs.

Environment categories: server-only `GEMINI_API_KEY`, `PINECONE_API_KEY`, `LANGSMITH_API_KEY`, database and object storage credentials, authentication verification settings, queue credentials and index/model configuration. The frontend receives only public API origin and public auth configuration. Validate configuration at startup; never commit secrets. Apply trace redaction before transmission, preferably omit document contents by default. Restrict LangSmith project access and select retention according to the user's privacy policy.

## Evaluation and deployment

Keep RAGAS and evaluation-only dependencies out of request functions when possible. Version a small, non-sensitive dataset with answerable, no-answer and adversarial examples; run evaluation offline or as a separately bounded job and record raw results, configuration, errors and dataset version. Monitor retrieval, answer grounding, citation accuracy and agent routing separately. Establish thresholds from a baseline with stakeholder review; do not label a model score as proof of security.

Verify model availability, pricing, limits and embedding dimensions before pinning models; exact model choices are intentionally open. Use provider timeouts, bounded exponential backoff with jitter for transient errors, and no automatic retry on invalid credentials. Measure per-operation latency, tokens where supplied and estimated cost with timestamped price assumptions. Vercel currently documents a 300-second Hobby function maximum with Fluid compute and request/response payload limits; actual project configuration and packaging must be verified at deployment. Sources: [Vercel limits](https://vercel.com/docs/functions/limitations), [Vercel background work](https://vercel.com/kb/guide/background-workers-on-vercel), [LangSmith redaction](https://docs.langchain.com/langsmith/redact-secrets).

## Decision records and risks

1. **Separate deployments:** enables independent releases; cross-origin authentication and CORS require testing.
2. **Postgres lexical search plus Pinecone dense search:** provides hybrid retrieval without requiring a sparse embedding model; operating two stores requires reconciliation.
3. **Durable jobs:** survive request termination; the queue/workflow remains unselected until cost and Hobby compatibility are verified.
4. **Hosted identity:** separates end-user identity from provider credentials; Supabase Auth and invited email/password sign-in are selected; live verification remains outstanding.
5. **Small bounded initial uploads:** improves feasibility on serverless; limits and file formats need user confirmation.

Open gates: select providers and regions; verify retention enforcement, MCP use case, production thresholds, model pricing and quotas; verify queue/workflow compatibility and deployment package size. No production-readiness claim is possible until these gates and the validation report pass.

## T01 authentication proposal (2026-12-30)

**Proposed; awaiting review.** Support multiple individually authenticated users with private, owner-scoped corpora; do not add shared workspaces in the initial release. This preserves FR-01 and the required two-user acceptance test. Use Supabase Auth with email and password and verified email addresses; restrict account creation to invited users initially. Use a separate operator authorization allowlist keyed by verified user ID for evaluation endpoints. Confirm the signup and invitation flow before implementation.

The Next.js frontend establishes the session and sends a short-lived user access token over HTTPS to the separate FastAPI deployment. FastAPI verifies the signature using the configured Supabase project's asymmetric signing keys, issuer, audience, expiry and subject, handles key rotation, and rejects invalid tokens. Derive the owner ID and Pinecone namespace from the verified subject, not request parameters. Check ownership on every data, job, citation and result operation; use database row-level policies as defense in depth, and explicitly scope privileged worker access. Restrict CORS to configured frontend origins. Define session refresh, sign-out and revocation behavior during T04; locally verified access tokens can remain valid until expiry after sign-out.

Supabase lists a $0 Free plan with 50,000 monthly active users, subject to plan limits and inactivity pausing; this is not a complete project cost estimate. Verify provider limits, email delivery configuration, region and account availability before deployment. Vercel Hobby is restricted to personal or non-commercial use; eligibility is a deployment gate. Sources: [Supabase pricing](https://supabase.com/pricing), [Supabase JWT verification](https://supabase.com/docs/guides/auth/jwts), [Supabase sessions](https://supabase.com/docs/guides/auth/sessions), [Vercel terms](https://vercel.com/legal/terms).

T01 baseline selections and remaining approval gates are recorded in [DECISIONS.md](DECISIONS.md). They do not waive any mandatory requirements or imply live verification.

## Confirmed retention and identity update

The owner confirms personal, non-commercial use, free services only, and a 90-day maximum from creation for user content, including secondary stores and user-information traces. Requested deletion must begin immediately where technically possible. Supabase Auth and Neon PostgreSQL are selected. See [DECISIONS.md](DECISIONS.md) for implementation, provider limits and unresolved enforcement gates. Earlier statements that these decisions or the retention period are undecided are superseded by this section.

## Retrieval prerequisite implementation

`document_chunks` now stores owner-bound text and character-offset provenance, with a composite owner/document foreign key, uniqueness by document and ordinal, cascading deletion, and RLS enabled. Migration `0002_document_chunks` was tested on an isolated Neon branch and applied to the configured Neon database. `persist_document_chunks` writes deterministic IDs within a caller-owned transaction and checks exact sequential replays; concurrent retry behavior remains unverified. Document expiry and deletion cascade to chunks.

Standalone ingestion adapters implement Gemini document embedding with a token-count guard and 768 dimensions, and bounded Pinecone vector upsert to a namespace derived from a server-supplied owner UUID. They have mocked HTTP contract tests only, no live provider verification, and are not connected to upload, a worker, or an API. The Pinecone caller must independently authorize every chunk. No semantic or lexical retrieval, reranking, context builder, or retrieval API is implemented. Preserve the original prerequisite gate: do not expose retrieval until durable ingestion, provider indexing, authorization, and retention are verified.

A server-only Supabase Storage adapter has been added with a private-bucket check, UUID-scoped content-addressed object keys and integrity checks. Its SDK interactions have fake-only tests; it is not wired to a route or worker. Live bucket privacy, auth, object versioning, 90-day deletion and provider behavior remain unverified.

## Durable ingestion milestone status

Migration `0003_job_leases` adds owner-scoped job idempotency keys, attempts, availability, lease expiry and fencing tokens. PostgreSQL `FOR UPDATE SKIP LOCKED` claim and bounded failure/backoff primitives have targeted Neon test-branch coverage. Migration 0003 has not been applied to production. These primitives are not connected to an upload route, worker, external queue, provider calls or retention cleanup, and do not by themselves constitute durable ingestion. A future worker must reconcile partial writes, lease loss, duplicate delivery, deletion races, and verification of vector visibility without allowing deleted data to reappear.
