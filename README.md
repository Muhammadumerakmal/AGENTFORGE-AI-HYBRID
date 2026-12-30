# AgentForge AI Hybrid

AgentForge is an in-progress agentic knowledge platform planned around hybrid retrieval, grounded answers, evaluation and tracing. **It is not yet a functional application or deployment.**

The intended architecture uses separate Next.js and FastAPI Vercel Hobby deployments, Supabase for identity, Neon for PostgreSQL, Pinecone for dense retrieval, PostgreSQL lexical retrieval, Gemini, LangGraph, MCP, LangSmith and RAGAS. See [decisions](docs/DECISIONS.md) for provisional choices, costs, limits and open gates. Docker is excluded.

## Repository

- `backend/app/`: FastAPI authentication and owner-scoped API, SQLAlchemy models, Alembic migrations, retention prototype, and isolated ingestion/ranking primitives.
- `backend/tests/`: foundational and dependency-free primitive tests.
- `frontend/src/`: explicitly unfinished Next.js shell.
- `docs/`: specification, plan, decisions, tasks, implementation and validation records.

## Local setup and checks

Prerequisites: Python 3.12 or 3.13, uv, Node.js and npm, with network access to package registries. From `backend/`, run `uv sync` then `uv run uvicorn app.main:app --reload`; test with `uv run pytest` and lint with `uv run ruff check .`. From `frontend/`, run `npm install`, `npm run dev`, `npm run lint`, and `npm run build`. Backend isolated tests, lint and formatting checks pass; the frontend shell build and lint pass. See the validation report for scope and warnings. The dependency-free subset can be run from `backend/` with `python -m unittest discover -s tests -p test_primitives.py -v`.

`backend/.env.example` lists placeholders only. Do not commit `.env` files or credentials. The health route is liveness only. A Supabase sign-in interface and owner-scoped API are implemented but have not been verified against live Supabase Auth. Neon connectivity and isolated PostgreSQL API tests have passed. Document metadata creation does not upload or ingest files. The chunk persistence helper and Supabase Storage/Gemini/Pinecone ingestion adapters are not wired to a worker; provider adapters have only mock tests. Retrieval and agent chat do not yet exist. Do not deploy it as the finished platform. Real deployment requires separate Vercel projects, eligible Hobby usage, service access, approved privacy and cost settings, secure configuration and successful end-to-end checks.

See [SPEC](docs/SPEC.md), [PLAN](docs/PLAN.md), [TASKS](docs/TASKS.md), [implementation record](docs/IMPLEMENT.md), [validation](docs/VALIDATION.md), and [repository guidelines](AGENTS.md).

## Authentication and persistence setup

Neon CLI writes a Git-ignored root `.env.local` with pooled `DATABASE_URL` and `DATABASE_URL_UNPOOLED`; the backend reads those values automatically and uses psycopg. Explicit values in the process environment or `backend/.env` take precedence. Copy `backend/.env.example` to `backend/.env` for the remaining settings; set `SUPABASE_URL`, the same project's asymmetric `SUPABASE_JWKS_URL`, a secret Neon pooled `DATABASE_URL` using `postgresql+psycopg://`, and the exact `FRONTEND_ORIGIN`. Alembic uses `DATABASE_DIRECT_URL` if supplied, otherwise Neon's `DATABASE_URL_UNPOOLED`. Keep all service credentials server-side. Configure Supabase email/password sign-in, verified users, disabled public signup and invitation access; verify these settings in your actual project. Copy `frontend/.env.example` to `frontend/.env.local` and set only the public project URL, publishable key and API origin. Browser sessions are memory-only; refreshing the page requires signing in again. Existing signed JWTs can remain valid until expiry after sign-out.

The initial and `0002_document_chunks` Alembic migrations have been applied to the configured Neon database. For a new database, test migrations on an isolated branch and then run `uv run alembic upgrade head` from `backend/`. The migration enables RLS without public policies; use a suitable server-side database role and verify its privileges and isolation. Do not expose direct database credentials to clients. `/v1/me` and the document metadata, conversation, message and job endpoints require a bearer token. No file upload exists yet.

A local cleanup invocation is `uv run python -m app.cleanup`; it is independent of server startup. The command is **not a complete production retention system**: no scheduler or object/vector deletion adapters exist. It exits nonzero for pending external deletion. The confirmed 90-day maximum cannot be guaranteed until cleanup scheduling, provider behavior, secondary stores and backup handling are implemented and tested. Do not use real user data yet. See [decisions](docs/DECISIONS.md).

For optional real PostgreSQL tests, set `TEST_DATABASE_URL` to a dedicated disposable PostgreSQL test database and run `uv run pytest -q -p no:cacheprovider`. The suite creates and drops randomly named test schemas there. Without it, API persistence tests use real local SQLite and do not verify PostgreSQL. Never point test settings at a production database.

## Separate Vercel projects

Set the frontend project root to `frontend` and the backend project root to `backend`. Each directory has a `vercel.json` selecting its framework. Configure each project's environment variables in its Vercel settings: backend values include pooled `DATABASE_URL`, `DATABASE_URL_UNPOOLED` (or `DATABASE_DIRECT_URL` for migration tooling), `SUPABASE_URL`, `SUPABASE_JWKS_URL` and `FRONTEND_ORIGIN`; the frontend uses only the public variables in `frontend/.env.example`. The local `.env.local` and `backend/.env` are ignored by Git and are not automatically deployed. Never put database credentials in `NEXT_PUBLIC_` variables. Neither Vercel project is connected or deployed yet.

## Retrieval prerequisite status

Hybrid retrieval is not available yet. The backend has isolated RRF, a chunk persistence helper, and unconnected Gemini embedding/Pinecone upsert adapters. `GEMINI_API_KEY`, `PINECONE_API_KEY`, and `PINECONE_INDEX_HOST` belong only in the backend environment; a synthetic Pinecone upsert/fetch/delete has passed against the configured index. Live Gemini and Supabase checks remain outstanding. Live private uploads, durable ingestion and retention enforcement must pass before a retrieval API can be implemented. See [validation](docs/VALIDATION.md) for tested scope.

## Ingestion configuration check

From `backend/`, `uv run python -m app.diagnostics` reports whether the required environment settings are present and checks basic URL shape; it does not connect to or validate any provider. Upload and worker execution are not implemented. The new `0003_job_leases` migration and queue primitives have been tested on an isolated Neon branch only and must not be mistaken for a deployed ingestion system. Do not start hybrid retrieval until the ingestion acceptance criteria in `docs/VALIDATION.md` pass.
