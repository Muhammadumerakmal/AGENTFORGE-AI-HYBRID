# Engineering Tasks

Status: proposed; all tasks are **not started**. Dependencies are prerequisite IDs. Each task requires a focused change, reviewable tests, documentation and recorded results. Paths are intended locations, not existing artifacts.

| ID | Task and expected files | Depends on | Acceptance and tests |
| --- | --- | --- | --- |
| T01 | Resolve identity, providers, retention, quotas, models and MCP scope; update `docs/PLAN.md` and `docs/SPEC.md`. | — | Decisions and costs recorded; unresolved items explicitly assigned. |
| T02 | Create `backend/` uv project, FastAPI health endpoint, configuration and pytest setup. | T01 | Health and missing-secret tests pass; uv lock and run commands documented. |
| T03 | Create `frontend/` Next.js TypeScript shell and checks. | T01 | Production build and lint pass; no server secrets exposed. |
| T04 | Implement verified sessions and owner-scoped authorization in `backend/app/auth/`; add login flow. | T02, T03 | Invalid sessions denied; two-user isolation tests pass. |
| T05 | Add migrations and private object storage adapters in `backend/app/storage/`. | T04 | Persistence and owner isolation verified against a test service; no credentials in client. |
| T06 | Implement validated text upload and durable job creation in `backend/app/ingestion/`. | T05 | Unsupported and oversized inputs rejected; idempotency and state transitions tested. |
| T07 | Implement durable worker, leases, retries and reconciliation. | T06 | Simulated interruption recovers or reaches visible failure; no duplicate chunks. |
| T08 | Implement chunking, provenance and Gemini embeddings. | T07 | Fixture boundaries and offsets pass; provider errors are sanitized. |
| T09 | Add Pinecone adapter and namespace/index configuration. | T08 | Mocked tests pass; isolated live upsert/query test passes with configured credentials. |
| T10 | Add Postgres lexical retrieval, dense retrieval, fusion and reranking. | T05, T09 | Ranking fixtures and cross-owner rejection pass; configured limits enforced. |
| T11 | Add bounded LangGraph retrieval, generation and verification. | T10 | Valid citations, abstention, deadline and step limit covered with deterministic fakes. |
| T12 | Add allowlisted MCP integration after selecting a use case. | T01, T11 | Fake-server tests cover schema, denial, timeout and tool failure; live integration recorded separately. |
| T13 | Add upload, status and question UI in `frontend/src/`. | T03, T04, T06, T11 | Browser workflow, errors, auth expiry and citation display tested. |
| T14 | Add privacy-preserving LangSmith traces and structured logs. | T06, T11 | Trace completeness and redaction tests pass; live trace verified without secrets. |
| T15 | Add versioned evaluation dataset and offline RAGAS/agent runner in `evals/`. | T11, T12 | Repeatable run records metrics, versions and errors; no fabricated scores. |
| T16 | Add Vercel configuration, environment examples and operations guide. | T02, T03, T07, T14 | Both builds deploy to separate preview projects; packaging, limits and secrets verified. |
| T17 | Run acceptance, security, performance and recovery checks; update `docs/VALIDATION.md`. | T13, T14, T15, T16 | Every mandatory requirement has evidence and status; blockers and regressions recorded. |

## Dependency map

T01 → T02/T03 → T04 → T05 → T06 → T07 → T08 → T09 → T10 → T11 → T12/T13/T14/T15 → T16 → T17. T14 and T16 also have the direct prerequisites shown in the table; T15 requires both T11 and T12. Work may overlap only when prerequisites are satisfied.

## Test checklist and definition of done

Run backend unit and integration tests, frontend checks, authorization and isolation tests, failure/recovery tests, evaluation fixtures, trace redaction checks and deployed end-to-end tests. Each task is done only when code, tests and documentation are reviewed, checks have recorded evidence, and dependencies are complete. The release is done only after all mandatory specification criteria pass; unavailable credentials or measurements remain blocked, not passed.
