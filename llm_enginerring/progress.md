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
| **Week 9** — FastAPI Backend (**NoteMind**) | ⏭ In Progress | Started 2026-12-05 | Sessions 1–5 done; **on Session 6** |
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
| **5** | Data correctness: ETag/`If-Match`, `FOR UPDATE`, `ON CONFLICT`, Postgres idempotency, deadlocks | [x] | 2026-12-30 (`If-Match` on PATCH & DELETE, `FOR UPDATE` on `users`, tag upsert, DB idempotency w/ `--workers 2`, race scripts) |
| **6** | AI streaming (SSE), 202 background jobs, timeouts, retries w/ jitter, quota, prompt injection | [ ] | **Up next** |
| **7** | Testing: real test DB w/ rollback, dependency overrides, fake AI, coverage, `ruff` | [ ] | — |
| **8** | Deploy & observability: JSON logs, liveness/readiness, Dockerfile, CI, Render, SLOs | [ ] | — |

### Session 5 Notes (Practice Tasks 2, 4, 6)

- **Task 2 (`FOR UPDATE` + `COUNT(*)` vs atomic `note_count` `UPDATE`):** Both still lock the single `users` row for that user until commit (other users never wait). Atomic `UPDATE users SET note_count = note_count + 1 WHERE id = :me AND note_count < :max RETURNING note_count` is `O(1)` and 1 round-trip with a shorter lock window if placed right before commit, whereas `FOR UPDATE` + `COUNT(*)` is simpler and can never drift out of sync on deletes.
- **Task 4 (`--workers 4`):** Fix still holds across multiple workers/pods because the row lock lives in Postgres (the shared writer DB), unlike Session 1's in-memory `dict` + thread lock which only protects a single process.
- **Task 6 (Single-user app?):** Yes — all four bugs can still affect a single user: two tabs editing the same note (lost update), double-click/two tabs creating notes (limit race), two tabs adding the same new tag (upsert race), and retries landing on different pods/processes with in-memory idempotency (duplicate notes).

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
