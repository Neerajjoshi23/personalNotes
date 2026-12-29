# LLM Engineering — Progress Tracker

> **Roadmap:** [`ai-learning-path.md`](ai-learning-path.md) · **Detailed past notes:** [`study-notes-archive.md`](study-notes-archive.md)
> **Started:** 2026-05-27

---

## Overall Progress

| Block | Status | Completed Date | Notes / Artifacts |
|---|---|---|---|
| **Week 1** — Foundations & Brochure Gen | ✓ Done | 2026-06-07 | API calls, tokenization, statelessness, JSON mode |
| **Week 2** — Chatbots & Tool Calling | ✓ Done | 2026-06-21 | Gradio, tool calling, multimodal |
| **Week 3** — Open-Source Models & Colab | ✓ Done | 2026-08-10 | HuggingFace, T4 GPU |
| **Week 4** — Advanced Techniques | ✓ Done | 2026-08-29 | — |
| **Week 5** — RAG & Evals + **TanStack RAG** | ✓ Done | 2026-10-17 | [`tanstack-rag-assistant/`](tanstack-rag-assistant/REVIEW.md) (hybrid + RRF, rerank, evals) |
| **Weeks 6–7** — Fine-Tuning (QLoRA/LoRA) | ⏸ Deferred | — | On-demand only |
| **Week 9** — FastAPI Backend (**NoteMind**) | ⏭ In Progress | Started 2026-12-05 | Sessions 1–4 done; **on Session 5** |
| **Week 10** — LangGraph + MCP Bridge | — | — | Next after Week 9 |
| **Flagship** — **HAR → SDK Studio** | — | — | [`projects/har-sdk-studio/SCOPE.md`](projects/har-sdk-studio/SCOPE.md) |
| **Week 8** — Course Agentic Capstone | — | — | Optional (after flagship) |

---

## Current Block: Week 9 — FastAPI Backend (NoteMind)

**Code:** `week9-fastapi/notemind/` · **Plan:** [`week9-fastapi/README.md`](week9-fastapi/README.md)

| Session | Topic | Status | Date / Notes |
|---|---|---|---|
| **1** | FastAPI core, Pydantic v2, `Depends`, settings, lifespan, `def` vs `async def` | [x] | 2026-12-05 |
| **2** | RFC 9457 `problem+json`, `X-Request-ID` (`ContextVar`), safe uploads, idempotency keys, CORS | [x] | 2026-12-05 |
| **3** | Postgres, SQLAlchemy 2.0, Alembic, M2M tags, `selectinload`, `EXPLAIN ANALYZE`, keyset pagination | [x] | 2026-12-10 |
| **3.5** | SQL by hand in `psql` (36 exercises) | [x] | 2026-12-25 |
| **4** | Auth & security: users, Argon2, JWT, IDOR protection, login throttle | [x] | 2026-12-29 (security/OWASP w/ `security.md`) |
| **5** | Data correctness: ETag/`If-Match`, `FOR UPDATE`, `ON CONFLICT`, Postgres idempotency, deadlocks | [ ] | **Up next** |
| **6** | AI streaming (SSE), 202 background jobs, timeouts, retries w/ jitter, quota, prompt injection | [ ] | — |
| **7** | Testing: real test DB w/ rollback, dependency overrides, fake AI, coverage, `ruff` | [ ] | — |
| **8** | Deploy & observability: JSON logs, liveness/readiness, Dockerfile, CI, Render, SLOs | [ ] | — |

---

## Completed Projects & Interview Artifacts

- **TanStack RAG Assistant** ([`tanstack-rag-assistant/REVIEW.md`](tanstack-rag-assistant/REVIEW.md)): Built ingestion, chunking, hybrid search + RRF, reranking, faithfulness, abstention, and eval harness (`eval/eval_set.jsonl`, `rag/judge.py`).
- **Interview Failure Story** *(from Week 5 or Flagship)*: `[ ]` Write 1-paragraph summary (bug → fix → before/after metric).
- **Cost & Latency Numbers** *(from Week 10 / Flagship Langfuse)*: `[ ]` Record `$/run` and `p50`/`p95` latency.

---

## Setup & Environment

- [x] **Ollama** v0.20.7 (`llama3.2` local, free)
- [x] **Python / `uv`** v0.11.16 (`.venv` via `uv sync`)
- [x] **Claude Enterprise** (via Adobe) + **Google Colab** (free T4 GPU)
