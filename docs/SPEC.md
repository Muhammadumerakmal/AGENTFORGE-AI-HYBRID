# Agentic Hybrid RAG Platform Specification

Status: Draft for review. Requirements marked **M** are mandatory; **O** denotes an optional enhancement. Thresholds below are initial acceptance targets, subject to the unresolved questions at the end.

## 1. Vision and users

An individual developer or small team needs a single interface to ingest documents, ask questions, and inspect grounded answers and agent behavior. The platform combines hybrid retrieval, bounded agent workflows, evaluation, and tracing while remaining practical on free or entry-level service tiers.

Primary personas: a knowledge user uploading and querying documents; an operator configuring services and investigating failures; and an evaluator checking retrieval and answer quality.

## 2. Scope and journeys

**M:** A user signs in, uploads a supported document, sees its processing status, asks a question, and receives an answer with citations or an explicit insufficient-evidence response. An operator can inspect failures and traces. An evaluator can run a repeatable evaluation set and view results. A controlled agent may use an approved MCP tool when required.

**M:** The initial upload format is UTF-8 text up to 1,000,000 bytes; unsupported formats must be rejected clearly. Support individually authenticated users and enforce a 90-day maximum retention from creation.

**M:** Support user-requested deletion. **O:** Streaming responses and additional document formats may be added after the mandatory workflow works.

Out of scope for the initial release: model training, unrestricted autonomous actions, public tool execution, and enterprise administration features.

## 3. Functional requirements

- **FR-01 (M):** Authenticate protected requests and prevent access to another user's documents and results; use Supabase Auth with verified user sessions.
- **FR-02 (M):** Accept only configured file types and limits; return actionable validation errors for rejected uploads.
- **FR-03 (M):** Persist each accepted document's owner, processing status and failure reason, and expose status to its owner.
- **FR-04 (M):** Extract, chunk, embed and index supported documents; each indexed chunk retains document and citation provenance.
- **FR-05 (M):** Retrieve both lexical and semantic candidates and combine them into ranked context, restricted to the authorized user's corpus.
- **FR-06 (M):** Generate an answer grounded in retrieved context with citations identifying source documents and locations where available; abstain when evidence is insufficient.
- **FR-07 (M):** Expose upload, processing status, question and answer workflows through a web interface and backend API.
- **FR-08 (M):** Surface external-service failures, timeouts and quota exhaustion without returning credentials or raw sensitive diagnostics to clients.
- **FR-09 (M):** Persist required state externally so function restarts do not lose documents, ownership or job status.
- **FR-10 (M):** Restrict MCP use to explicitly configured tools, validate inputs and outputs, and report tool failure to the workflow.

## 4. Retrieval, agents and evaluation

- **RAG-01 (M):** Preserve source identity and location through ingestion, retrieval and answer generation; cited sources must belong to the caller's authorized corpus.
- **RAG-02 (M):** Apply a configurable context budget and retrieval limits; use a documented reranking step before answer generation.
- **AG-01 (M):** Use LangGraph for a bounded workflow with explicit state transitions, a configurable step limit and a deadline.
- **AG-02 (M):** Separate retrieval, answer generation and verification responsibilities; verification must identify unsupported claims and trigger an abstention or bounded correction.
- **AG-03 (M):** Treat retrieved documents and tool outputs as untrusted data; they must not override system instructions or grant tool permissions.
- **EV-01 (M):** Maintain a versioned evaluation dataset with questions, expected evidence and expected outcomes, including no-answer and adversarial cases.
- **EV-02 (M):** Run RAGAS evaluation and report applicable retrieval and answer metrics with dataset and configuration versions; record errors and unavailable metrics rather than inventing scores.
- **EV-03 (M):** Measure agent routing, tool selection, tool execution, state transitions and step-limit behavior on repeatable cases. Quantitative release thresholds require a baseline and approval.

## 5. Observability, security and reliability

- **OBS-01 (M):** Trace ingestion and query workflows in LangSmith, including relevant steps, errors and durations; record token usage and estimated cost when the provider supplies sufficient data.
- **SEC-01 (M):** Keep Gemini, Pinecone and other service credentials server-side in environment-managed secrets; do not include them in logs, traces or client responses.
- **SEC-02 (M):** Enforce authorization on every document, retrieval and result operation. Minimize sensitive data sent to tracing and document the chosen trace redaction and retention policy.
- **SEC-03 (M):** Validate inputs, constrain upload sizes, and use bounded retries with timeouts for transient external failures. Do not retry authentication failures indefinitely.
- **NFR-01 (M):** Clearly report queued, processing, completed and failed ingestion states. Interrupted work must be recoverable or explicitly marked failed.
- **NFR-02 (M):** Record latency, external quota errors and processing failures; performance targets must be measured against an agreed workload.
- **NFR-03 (M):** Avoid reliance on local function filesystem or in-process background work for durable state or jobs.

## 6. Constraints and dependencies

The frontend is Next.js and TypeScript; the backend is Python and FastAPI, managed with uv. Frontend and backend deploy independently on Vercel Hobby. Pinecone supplies vector storage; Google Gemini supplies generation and embeddings; Gemini access uses an API key. LangGraph, LangSmith, RAGAS and MCP are required. Docker is prohibited. Supabase Auth and Neon PostgreSQL are selected; private object storage is proposed as Supabase Storage. Job handling and provider compatibility still require verification.

Vercel function duration, payload, memory and deployment limits, and provider quotas, pricing and model availability must be verified against current documentation during planning and deployment. Large uploads or long-running ingestion must be rejected or handled through a durable design within the selected limits. Service accounts and provider access are dependencies; the platform must expose actionable errors when unavailable.

## 7. Acceptance and failure scenarios

A release candidate passes only when mandatory requirements are demonstrated with recorded tests and deployment evidence. At minimum, an authorized user can upload an accepted document, observe successful indexing, ask an answerable question, and follow a citation to authorized source evidence. A second user cannot access that document or its retrieval results. An unanswerable question produces an explicit insufficient-evidence response. An invalid or oversized upload is rejected. Simulated provider timeout, quota error, tool failure and step-limit exhaustion produce bounded, visible failures. Evaluation runs report actual measurements and trace identifiers, with any unavailable check marked blocked or not tested.

Risks include free-tier quotas and cost, inaccurate citations or evaluation judgments, prompt injection, unbounded workload, data leakage through traces, and serverless execution limits. Planning must address each risk without claiming unverified provider capabilities.

## 8. Consistency review and unresolved decisions

The confirmed Gemini API key authenticates the application to Gemini; it does not by itself identify end users. User authentication and authorization therefore use a separate Supabase Auth decision. Persistence uses PostgreSQL; private object storage, durable job execution and lexical retrieval require implementation and live verification. Citation granularity depends on document parsing. The required reranking method and MCP use case remain open. Free-tier compatibility and realistic latency, quality, coverage and cost targets cannot be guaranteed until providers, workload and datasets are assessed.

Open questions: validate the MCP use case and provider availability, expected corpus and workload, data region, and quality and latency release thresholds. The account model, initial format, budget and 90-day retention decision are recorded in DECISIONS.md.

### T01 authentication proposal

The proposed account model is multiple individually authenticated users with private owner-scoped corpora, using Supabase Auth and invitation-restricted email/password sign-in. This account model is selected; implementation and live provider validation are incomplete, and FR-01 and the two-user acceptance case remain mandatory. See [PLAN.md](PLAN.md#t01-authentication-proposal-2026-12-30) for token verification, operator authorization and deployment limitations. Other T01 decisions remain open.

T01 implementation defaults and unresolved owner approvals are recorded in [DECISIONS.md](DECISIONS.md). They remain subject to verification and do not replace the acceptance criteria above.

## Confirmed retention and identity update

The owner confirms personal, non-commercial use, free services only, and a 90-day maximum from creation for user content, including secondary stores and user-information traces. Requested deletion must begin immediately where technically possible. Supabase Auth and Neon PostgreSQL are selected. See [DECISIONS.md](DECISIONS.md) for implementation, provider limits and unresolved enforcement gates. Earlier statements that these decisions or the retention period are undecided are superseded by this section.
