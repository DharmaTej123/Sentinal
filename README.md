# Sentinel

A multi-agent customer support system: tickets get classified, researched against a knowledge base, drafted, self-critiqued against policy, and either auto-sent or routed to a human reviewer -- with every decision logged for audit and eval.

Built as a portfolio project to be architecturally honest under interview questioning, not just demo-shaped. Every component listed below has been run against real infrastructure (a live Postgres instance, real HTTP requests, an actual separate MCP process) and verified, not assumed correct from the code alone.

## What it does

1. A customer submits a ticket.
2. **Intake/Classifier** tags category, urgency, and sentiment.
3. **Retriever** pulls relevant knowledge-base content via hybrid search (pgvector + full-text, fused with Reciprocal Rank Fusion) -- called through a standalone **MCP server**, not an in-process function call.
4. **Responder** drafts a reply grounded in the retrieved context.
5. **Critic** scores the draft on factual grounding, policy compliance, and tone. If it fails, **Reviser** rewrites it using the critic's feedback, looping back to Critic (capped at 2 revisions).
6. **Escalation Router** decides auto-send vs. human review -- refund/legal categories always escalate regardless of draft quality, plus low-confidence, no-KB-match, and critic-exhausted cases.
7. A hard, regex-based guardrail runs independently of the LLM critic and can force escalation even if the critic's judgment was wrong -- verified to do exactly that in testing.
8. Escalated tickets land in a human review queue where an agent can approve, edit, or reject the draft. Every action is logged for audit and future eval.

## Architecture

```
Intake -> Retriever -> Responder -> Critic --pass--> Escalation Router --> auto-send OR HITL queue
                          ^            |
                          |          fail
                          +-- Reviser <+   (capped at 2 revisions)
```

The Retriever and the ticket-CRUD layer (post message, update status, create escalation) are exposed as MCP tools on a standalone server process; the graph calls them over the protocol rather than importing the functions directly -- confirmed via the MCP server's own access log showing real cross-process requests during a graph run.

## Tech stack

| Layer | Choice |
|---|---|
| Agent orchestration | LangGraph, LangChain |
| LLM | Anthropic Claude (pluggable: deterministic mock LLM for offline dev/testing) |
| Tool protocol | MCP (Model Context Protocol) |
| RAG | pgvector + Postgres full-text search, RRF fusion, two-stage reranking |
| Backend | FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL (pgvector extension) |
| Frontend | Next.js, TypeScript, Tailwind |
| Eval | Custom harness, RAGAS (isolated venv) |

## Design decisions worth knowing about

- **Pluggable providers everywhere it matters.** Embeddings, LLM client, and reranker all follow the same pattern: real provider for production, deterministic offline fallback for dev/testing, explicitly labeled as such.
- **pgvector over a dedicated vector DB** -- one database, one backup story, at this project's scale.
- **RAGAS runs in an isolated virtualenv** (`eval/.venv-ragas`). `ragas` requires `langchain-core<1.0`; LangGraph 1.x requires `langchain-core>=1.4`. Installing them together breaks one or the other -- confirmed by actually breaking the main stack once.
- **The refund/compensation guardrail is deterministic, not prompted** -- a regex check independent of the critic, proven to catch cases where the critic's own judgment was wrong.

## What's honestly not done yet

- **No real-model evaluation.** Every metric here was produced against the deterministic mock LLM. None of it is evidence of real Claude model performance -- that's the most important remaining step.
- RAGAS faithfulness/context metrics need a live `ANTHROPIC_API_KEY` to actually compute.
- Override rate is a critic-self-consistency proxy, not real human-audited data.
- PII redaction, a toxicity guardrail, and query rewriting were scoped as stretch goals and not built.
- Not deployed to AgentCore or any other hosting target.

## Running it locally

```bash
docker compose -f infra/docker-compose.yml up -d db

cd apps/api
pip install -r requirements.txt
alembic upgrade head          # or: python -c "from db.session import Base, engine; from db import models; Base.metadata.create_all(engine)"
python ../../rag/ingest.py

uvicorn main:app --reload &
python ../../mcp_server/server.py &

cd ../web && npm install && npm run dev

python eval/run_eval.py
python eval/override_rate.py
eval/.venv-ragas/bin/python3 eval/ragas_eval.py   # needs ANTHROPIC_API_KEY
python eval/generate_dashboard.py
```

Without `ANTHROPIC_API_KEY` / `VOYAGE_API_KEY` set, the system runs on its deterministic offline fallbacks -- useful for verifying the pipeline, not representative of real response quality.
