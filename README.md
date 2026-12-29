# AgentForge AI Hybrid

AgentForge AI Hybrid is a planned agentic knowledge platform combining hybrid retrieval, grounded answers, agent workflows, evaluation, and observability.

## Status

The repository currently contains planning documents only. The application, tests, provider integrations, and deployment configuration have not yet been implemented. The specification is a draft, and service and product decisions remain open.

## Planned technology

- **Backend:** Python, FastAPI, and uv
- **Frontend:** Next.js and TypeScript
- **Retrieval and AI:** Pinecone, Google Gemini, Gemini embeddings, and LangGraph
- **Evaluation and observability:** RAGAS and LangSmith
- **Tool integration:** MCP
- **Deployment:** separate frontend and backend projects on Vercel Hobby

Docker is excluded from the project requirements.

## Documentation

- [Specification](docs/SPEC.md): requirements, acceptance criteria, risks, and open questions.
- [Architecture plan](docs/PLAN.md): proposed system design and deployment approach.
- [Task breakdown](docs/TASKS.md): implementation sequence and acceptance checks.
- [Implementation record](docs/IMPLEMENT.md): current progress and planned order of work.
- [Validation report](docs/VALIDATION.md): verification approach and current status.
- [Repository guidelines](AGENTS.md): contributor guidance.

## Getting started

There is no application to install or run yet. Review the specification and architecture plan, resolve the open decisions in task T01, and follow the task breakdown to establish the development environment. Add setup and test commands here as the implementation is introduced.
