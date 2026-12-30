# Validation report

Date: 2026-12-30. Status: **not ready for acceptance**.

| Area | Status | Evidence |
| --- | --- | --- |
| JWT and protected routes | Passed offline only | `uv run pytest -q -p no:cacheprovider`: valid, invalid, expired, wrong issuer/audience/role, and missing tokens tested through `/v1/me`. The JWKS endpoint is simulated; no live Supabase sign-in test. |
| Owner isolation | Passed on local SQLite only | API tests cover own and cross-user document, conversation, message, job and delete requests, plus rejection of a client-supplied owner. Neon PostgreSQL RLS and real Supabase Auth not tested. |
| Persistence and migrations | Partial | Alembic migrations applied to real SQLite files; data survived reopening the database and a new test client. PostgreSQL migration SQL generated offline, but no PostgreSQL connection or real process-restart integration was tested. |
| Retention and deletion | Partial / blocked | Tests cover expired documents and conversations, message cascading, retry after a simulated external failure, and pending deletion status. No scheduler, external deletion adapters, provider guarantees, trace/evaluation cleanup or backup process; the 90-day deadline is not guaranteed. |
| Backend suite and style | Passed for available scope | `uv run pytest -q -p no:cacheprovider`: 12 passed, 5 subtests passed, one Starlette TestClient deprecation warning. `uv run ruff check app migrations tests` and `uv run ruff format --check app migrations tests`: passed. |
| Frontend | Passed for build only | `npm run lint` and `npm run build` passed. Live login and browser workflows not tested. |
| Durable ingestion, retrieval and agents | Not tested | Not implemented; metadata creation is not ingestion. |
| Neon / Supabase Auth / Pinecone / LangSmith / RAGAS / deployment | Blocked | No test accounts, external credentials or deployments available. No live evidence or evaluation metrics. |

A local SQLite test or simulated provider is not proof of PostgreSQL isolation, external deletion, or production readiness. Do not ingest real user data until the 90-day deadline and provider/backup deletion behavior are verified end to end.

## Neon live checks

The requested production branch's pooled and direct database connections each returned `SELECT 1 = 1`. Read-only table inspection found no application tables. Neon deployment reported the configuration already matched, followed by a failed API-authentication warning when refreshing environment variables; the variables pulled by initialization worked for these connection checks. No authenticated application-to-Neon CRUD test, migration test on a development branch, or production schema migration has run.

`npm run build` passed at the repository root. Local HTTP checks: frontend `/` 200, backend `/health` 200, unauthenticated `/v1/me` 401. `uv run pytest -q -p no:cacheprovider`: 13 passed and 5 subtests passed, with one Starlette deprecation warning. The automated API tests still use SQLite and a simulated JWKS endpoint.

## Neon production setup and isolated PostgreSQL tests

Neon `config plan` and `deploy` both reported the production configuration already matched; deploy refreshed five variables into the ignored local `.env.local`. A schema-only test branch on the Free plan was created with automatic expiry. Four API integration tests passed on real Neon PostgreSQL (`uv run pytest -q tests/test_api_persistence.py -p no:cacheprovider --maxfail=1`, 45.72 seconds); their JWKS server and external deletion adapter were simulated.

After checking for table conflicts, `uv run alembic upgrade head` succeeded on the selected Neon production database. A read-only query through the pooled connection verified revision `0001_initial`, six application tables and RLS enabled on each. Live Supabase authentication, RLS behavior for non-owner roles, private object storage, the scheduler, external deletion, Vercel deployment and the 90-day deadline remain unverified or unimplemented.

The separate Vercel configuration files parsed as JSON and `npm run build` passed after their addition. This is not evidence of a Vercel deployment or backend Vercel build.

## Hybrid retrieval prerequisites ? latest results

| Check | Result | Evidence and limitation |
| --- | --- | --- |
| Protected routes and isolation | Partial | Existing authenticated API tests pass with synthetic JWTs and a simulated JWKS endpoint; two-user API isolation has passed against an isolated Neon PostgreSQL branch. Live Supabase login and RLS role policies are unverified. |
| Document and chunk persistence | Partial | Migration `0002_document_chunks` applied to the configured Neon database, with RLS enabled. Chunk foreign-key isolation, duplicate prevention, cascade, exact sequential replay, and persistence passed using synthetic data on an isolated Neon branch. No actual uploaded document has been ingested. |
| Gemini embeddings and Pinecone indexing | Blocked for live validation | Six HTTP contract tests use mock transports; no provider credentials or configured index are available. No real embedding or index query was run. |
| Durable ingestion and retrieval | Blocked | A live-verified upload workflow, durable queue/worker/recovery, 90-day enforcement, lexical and semantic retrieval, reranking, context construction and retrieval API are absent. Existing RRF is an isolated unit-tested primitive. |
| Backend checks | Passed for available scope | `uv run pytest -q -p no:cacheprovider`: 23 passed, 5 subtests passed, one Starlette TestClient deprecation warning. Ruff lint and formatting passed. |

These latest results supersede earlier status rows where they differ. Mocked provider results are not evidence of live integration. Do not ingest real user content until retention, access isolation, and deletion across stores are verified.

A private Supabase Storage adapter has two isolated fake-SDK tests; the bucket, credentials, object versioning and real upload/download/delete behavior have not been verified. The latest backend suite is 23 passed, 5 subtests passed, with one Starlette deprecation warning.

## Durable ingestion milestone ? latest evidence

| Check | Result | Evidence / limitation |
| --- | --- | --- |
| Configuration | Partial | `uv run python -m app.diagnostics` reports database configured and Supabase Auth/storage, Gemini and Pinecone settings missing; validates configuration shape only. |
| Upload | Partial | Standalone filename/MIME/UTF-8/size tests pass; no file upload endpoint or durable submission exists. |
| PostgreSQL job leases | Partial | Three isolated Neon tests passed for concurrent claim, lease expiry/fencing, backoff/terminal failure and owner-scoped idempotency. No enqueue integration, active worker, outbox or crash-to-completion test. Migration 0003 is not applied in production. |
| Provider and recovery | Blocked | No live Gemini, Pinecone or Supabase Storage access; no end-to-end worker, partial-index reconciliation, or real provider failure recovery test. |
| Deletion and retention | Blocked | External deletion adapters and deadline-aware scheduler are not connected; 90-day enforcement and deletion race safety are unproven. |
| Backend checks | Passed for available scope | `uv run pytest -q -p no:cacheprovider`: 33 passed, 3 PostgreSQL-only skipped, 5 subtests passed, one warning. The 3 skipped cases passed separately against isolated Neon. Ruff checks passed. |

The milestone acceptance criteria do not pass; retrieval and LangGraph remain unstarted. No real user data should be ingested until authorization, deletion, retention and all provider checks pass.

## Pinecone credential check

A read-only Pinecone index-list request returned HTTP 200 with zero indexes. The key is configured in the ignored backend environment, but no index host is configured and no upsert, retrieval, or deletion was tested. Supabase Auth/storage and Gemini settings remain missing. Index creation remains pending confirmation that the organization uses the free Starter plan.

## Pinecone live index check

The owner confirmed the free Starter plan. Created `agentforge-hybrid` as a 768-dimensional cosine dense-vector index in AWS us-east-1. A live synthetic vector upsert and fetch succeeded; deletion was confirmed by fetch and index statistics reported zero vectors. One empty namespace remained in index statistics. This verifies the standalone Pinecone adapter only; no Gemini embedding, Supabase upload, durable ingestion worker or real user-data deletion was tested. The backend key and index host are stored locally in ignored configuration.

A second live synthetic Pinecone test upserted two vectors for separate documents in one owner namespace. Owner/document-filtered deletion removed the target while the other remained; both synthetic vectors were then removed and absence was confirmed. This tests the standalone adapter only: retention and ingestion are not wired to it, concurrent deletion races remain unverified, and no Gemini or Supabase live test occurred. After this change `uv run pytest -q -p no:cacheprovider` reported 34 passed, 3 PostgreSQL-only skipped, 5 subtests passed and one Starlette deprecation warning; Ruff lint and formatting passed.

Final read-only index statistics after both synthetic tests: zero vectors, two namespaces reported. Namespaces were not deleted.
