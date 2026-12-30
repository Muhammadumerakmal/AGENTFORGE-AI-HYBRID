# Implementation record

Status: **in progress; application not functional or deployed**. See [DECISIONS.md](DECISIONS.md), [TASKS.md](TASKS.md), and [VALIDATION.md](VALIDATION.md).

## 2026-12-30

- T01 in progress: documented candidate service architecture, provider limits, free-only budget, and unresolved privacy, use eligibility and deployment gates in `docs/DECISIONS.md`. No external services created.
- T02 in progress: `backend/pyproject.toml`, `backend/uv.lock`, FastAPI liveness endpoint, configuration skeleton, environment example and tests. Missing-service detection is isolated; startup enforcement is not yet implemented.
- T03 in progress: Next.js shell and dependency lockfile. `npm run lint` and `npm run build` pass; shell explicitly states the product is unfinished. Acceptance depends on T01 and the actual UI remains unbuilt.
- T04 in progress: standalone JWT verifier and offline tests. It is not connected to any route or identity service; full authentication and isolation are untested.
- T08/T10 partial independent work: UTF-8 validation, deterministic character-offset chunking, reciprocal-rank fusion, and isolated tests. These are not wired to services and do not satisfy task acceptance.
- T15 partial independent work: four synthetic evaluation cases in `evals/dataset.json`. No RAGAS runner, metrics or integration exists.
- Backend: `uv run pytest -q -p no:cacheprovider` — 8 passed, 5 subtests passed, one Starlette deprecation warning. `uv run ruff check app tests` passed; `uv run ruff format --check app tests` passed.
- No deployment, live integrations, actual RAGAS scores, or security acceptance results. No commit was created.

## Authentication, isolation and persistence update

- Confirmed owner decisions: personal/non-commercial, free services only, and 90-day maximum retention. Updated `docs/DECISIONS.md`, `docs/SPEC.md` and `docs/PLAN.md`.
- Added `backend/app/auth/dependencies.py`, authenticated `/v1` API routes in `backend/app/api.py`, and an in-memory Supabase email/password sign-in interface in `frontend/src/app/page.tsx`. The existing JWT verifier checks signature, issuer, audience, expiry, role and UUID subject. Live Supabase sign-in and invitations remain unverified.
- Added SQLAlchemy owner-scoped users, documents, conversations, messages, jobs and deletion markers; database session handling; and Alembic migration `0001_initial`. Migration SQL generated offline for PostgreSQL. Live PostgreSQL execution, RLS and persistence remain unverified.
- Added `backend/app/retention.py` and `backend/app/cleanup.py`: expired DB records are removed by an independent invocation and external work receives retry markers. The command has no working object/vector deletion adapters or scheduler; deadline, provider, backup and trace enforcement are blocked. Document metadata is not an upload and creates no ingestion job.
- `cd backend; uv run pytest -q -p no:cacheprovider`: 12 passed, 5 subtests passed, one Starlette TestClient deprecation warning. API tests use real SQLite and a fake JWKS endpoint, not a live Supabase or PostgreSQL database. `uv run ruff check app migrations tests` and `uv run ruff format --check app migrations tests`: passed. Frontend `npm run lint` and `npm run build`: passed.
- Attempted to obtain official portable PostgreSQL for local integration tests; the download did not complete. No database service or external account was provisioned. T04 and T05 remain in progress; T06/T07 not started.

- The owner selected Neon DB for PostgreSQL, replacing the earlier Supabase PostgreSQL proposal; Supabase Auth remains selected. Neon free-tier limits and pooling guidance are recorded in DECISIONS.md. Live Neon and Supabase Auth remain unverified.

## Neon setup

- Neon CLI 9.26.0 linked project `withered-meadow-85839874`, production branch. The generated `neon.ts` declares Postgres only; `neon deploy` reported no policy changes, but its final environment refresh was rejected by Neon authentication. Initial `neon init` had already written the database variables to ignored `.env.local`.
- The FastAPI settings now read the root Neon environment, normalize Postgres URLs to SQLAlchemy's psycopg driver, and use `DATABASE_URL_UNPOOLED` for Alembic when no explicit direct URL is set.
- Pooled and direct live Neon connections each returned `SELECT 1 = 1`; read-only inspection found none of the application's tables. Application migrations have not been applied or verified on an isolated Neon branch.
- Root `npm run build` passed. Next.js and FastAPI started locally; frontend `/` returned 200, backend `/health` returned 200 and unauthenticated `/v1/me` returned 401. These do not prove a complete authenticated database workflow. Backend tests: 13 passed, five subtests passed, one Starlette deprecation warning.

## Neon configuration follow-up

- Neon CLI authentication recovered. `neon config plan` reported no changes; `neon deploy` completed and refreshed root `.env.local` with five Neon variables. The organization reported the Free plan.
- Created schema-only temporary branch `agentforge-migration-test-0ada8825` (automatic expiry 2026-12-31 UTC). `uv run pytest -q tests/test_api_persistence.py -p no:cacheprovider --maxfail=1` with a private direct `TEST_DATABASE_URL` pointing to that branch: **4 passed**, one Starlette TestClient deprecation warning, 45.72 seconds. It exercised Alembic, API ownership, local JWT verification against a fake JWKS endpoint, persistence through reconnection, and simulated external deletion retry on real Neon PostgreSQL. It does not prove live Supabase Auth, external deletion, or RLS policy enforcement.
- Production inspection found no conflicting application table names. Applied `uv run alembic upgrade head` to the requested production branch; it completed successfully. Read-only verification through the pooled connection found Alembic revision `0001_initial`, 6/6 application tables, and RLS enabled on all six. RLS flags alone are not proof of correct role permissions.
- T04 and T05 remain in progress: live Supabase sign-in, account restrictions, role permissions and object storage are not verified. Retention scheduler and external deletion remain incomplete; do not store real user content. Separate Vercel projects and their environment variables have not been configured or deployed.

## Vercel configuration

Added separate `backend/vercel.json` and `frontend/vercel.json` framework presets and documented project roots and environment handling. Both files parsed as JSON; root `npm run build` passed. The projects are not linked or deployed, and live Supabase authentication and retention remain incomplete.

## Hybrid retrieval prerequisite work

- Added `backend/app/db/models.py` chunk model and migration `0002_document_chunks`; validated migration, owner foreign-key isolation, duplicate ordinal and cascading deletion on an isolated Neon PostgreSQL branch, then applied the additive migration to the configured Neon database. Read-only verification returned revision `0002_document_chunks` and RLS enabled for the chunk table. RLS enforcement for non-owner roles remains unverified.
- Added `backend/app/ingestion/chunks.py` for owner-scoped, deterministic chunk persistence and exact sequential replay detection inside the caller's transaction. A synthetic-data persistence/replay test passed on the isolated Neon branch. This is not a complete ingestion pipeline; concurrent replay, private storage, durable scheduling, retry and recovery are unverified.
- Added `backend/app/ingestion/providers.py`: Gemini document embeddings with token-count guard and 768 output dimensions; Pinecone upsert with UUID-derived owner namespace, minimal metadata, bounded batch, timeout and sanitized errors. Six provider tests use `httpx.MockTransport`; no live provider calls were made. These adapters are not wired to jobs or routes.
- `uv run pytest -q -p no:cacheprovider`: 23 passed, five subtests passed, one Starlette TestClient deprecation warning. `uv run ruff check app migrations tests` and `uv run ruff format --check app migrations tests`: passed.
- No retrieval pipeline, endpoint, reranker, context builder, RAG quality score or LangGraph agent was created. Retrieval remains gated by the missing prerequisites.

- Added `backend/app/ingestion/storage.py` using the Supabase Python SDK for private-bucket checks, bounded validated text uploads, owner-scoped keys, downloads and deletion. Two fake-SDK tests pass. No route or worker uses it, and no live bucket was accessed. The SDK was added to `backend/pyproject.toml` and `uv.lock`; configuration examples include `SUPABASE_STORAGE_SECRET` and `SUPABASE_STORAGE_BUCKET`.

## Durable ingestion milestone

- Added `backend/app/ingestion/jobs.py` and additive migration `0003_job_leases.py`; existing migrations and data were preserved. The primitives use PostgreSQL row locks, lease tokens, attempt counts and bounded exponential retry. They are not wired to a worker, upload route, queue, or provider adapters. Migration 0003 was tested only on isolated Neon schemas and is not applied to the production database.
- Added standalone upload filename, MIME, UTF-8 and size validation and a configuration-only `uv run python -m app.diagnostics` command. Diagnostics reported the database configured, while Supabase Auth/storage, Gemini and Pinecone settings were missing; no provider values were printed and no live provider request was made.
- Backend checks: `uv run pytest -q -p no:cacheprovider` ? 33 passed, 3 skipped PostgreSQL-only tests, 5 subtests passed, one Starlette deprecation warning. Each skipped test was run against the isolated Neon branch separately: 3 passed in total, exercising concurrent claims, lease expiry/fencing, retry backoff, terminal failure and per-owner idempotency constraints. Ruff lint and formatting checks passed.
- No upload, end-to-end worker, 90-day physical-retention guarantee, deletion adapter or live Gemini/Pinecone/Supabase integration exists. Hybrid retrieval was not started.

## Pinecone configuration

The Pinecone API key was configured locally without committing it. A read-only index-list request succeeded and found no indexes. A compatible 768-dimensional cosine index and its host remain unconfigured; account plan confirmation is required to respect the free-only budget.

A Starter-plan `agentforge-hybrid` Pinecone dense-vector index was created at 768 dimensions, cosine, AWS us-east-1. The host was stored locally; a synthetic adapter upsert, fetch and delete succeeded, with zero vectors afterward. One empty namespace remained. Supabase, Gemini and the durable ingestion pipeline are still unverified.

Added an owner-namespace and document-filtered Pinecone deletion adapter. A live synthetic two-document test confirmed scoped deletion and cleaned up both test vectors. This adapter is not connected to retention cleanup; eventual consistency and racing-worker reconciliation remain outstanding. Backend checks: 34 passed, 3 PostgreSQL-only skipped, 5 subtests passed, one warning; Ruff passed.
