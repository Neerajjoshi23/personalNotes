# AI Engineering Learning Path — Neeraj

> **Goal:** Strong AI Application Engineering skills + a deployed, evaluated flagship project (`har-sdk-studio`).
> **This doc = the map.** [`progress.md`](progress.md) = the log. [`study-notes-archive.md`](study-notes-archive.md) = detailed past notes.

---

## Current Focus & Sequence

**Week 5 ✓ → Week 9 FastAPI *(in progress)* → Week 10 LangGraph + MCP → Flagship (`har-sdk-studio`) → AI System Design**

- **Rules:**
  - Do not start a new course until **Week 10** and the flagship are done.
  - A week is done when its completion checks pass, not by calendar date. Never skip evals, failure-path tests, or security checks.
  - **Setup:** Ollama (`llama3.2` local) · `uv sync` (`.venv`) · Claude Enterprise via Adobe · Google Colab (GPU).

---

## Core Track (Weeks 1–10)

| Week | Topic | Folder / Doc | Status |
|---|---|---|---|
| **1–4** | LLM foundations, chatbots/tool calling, open-source HF/Colab, advanced | `week1/`–`week4/` | ✓ Done |
| **5** | RAG, embeddings, vector DB, evals + **TanStack RAG Assistant** | [`tanstack-rag-assistant/`](tanstack-rag-assistant/REVIEW.md) | ✓ Done (2026-10-17) |
| **6–7** | Fine-tuning (QLoRA/LoRA) | `week6/`–`week7/` | ⏸ Deferred (on-demand) |
| **8** | Autonomous agentic AI (course capstone) | `week8/` | Optional (after flagship) |
| **9** | **FastAPI backend (NoteMind, 9 sessions)** | [`week9-fastapi/README.md`](week9-fastapi/README.md) | ⏭ **In progress (at S3.5)** |
| **10** | **LangGraph + MCP bridge (6 sessions)** | See table below | Next after Week 9 |

---

## Week 9 — FastAPI Backend (NoteMind)

Full 9-session plan & checklists: [`week9-fastapi/README.md`](week9-fastapi/README.md).
Builds production Python backend skills (FastAPI, Postgres/Alembic, Auth/IDOR, `FOR UPDATE`/ETags, SSE streaming, background jobs, retries, pytest, Docker/deploy) that transfer directly into `har-sdk-studio`.

---

## Week 10 — LangGraph + MCP Bridge (6 Sessions)

Use official [LangGraph docs](https://docs.langchain.com/oss/python/langgraph/overview) and [MCP docs](https://modelcontextprotocol.io/docs). Build a small prototype (retrieve → grade evidence → answer with citations, or propose action → human approval → execute).

| Session | Read & Implement | Completion Check |
|---|---|---|
| **1** | Typed workflow state, nodes, edges, `START`/`END` | Build a deterministic graph before adding an LLM |
| **2** | Model call + document-search tool + structured output validation | Application code rejects unknown IDs & malformed outputs |
| **3** | Conditional routing, bounded retries, termination | Test empty search, invalid output, exhausted retry budget |
| **4** | [Checkpoints](https://docs.langchain.com/oss/python/langgraph/persistence) + [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) for approval | Pause, resume with approval/rejection, prevent duplicate side effects |
| **5** | Tests, small eval set, tracing (Langfuse) | Run normal, invalid, rejected, and failed workflows |
| **6** | **MCP mini task** — small Python MCP server for doc-search | Clear schema, rejects bad input, read-only; explain tool-poisoning risks |

---

## Flagship & Interview Prep

- **Flagship Project:** [`projects/har-sdk-studio/SCOPE.md`](projects/har-sdk-studio/SCOPE.md) — HAR → dependency graph (LangGraph + HITL) → React Flow canvas → typed TS SDK validated by `tsc` + replay against recorded traffic.
- **AI System Design:** Covered in [`../SystemDesign/system-design-roadmap.md`](../SystemDesign/system-design-roadmap.md) (**AI-1** through **AI-6**: Enterprise RAG w/ ACLs, Production Agents, AI Gateway & Guardrails, ChatGPT Streaming, Eval/CI-CD, Copilot).
- **Two personal artifacts to capture during Week 10 / Flagship:**
  1. **A real failure story** (retrieval/generation/abstention failure + fix + measured before/after eval metric).
  2. **Real cost & latency numbers** (`$/run` and `p50`/`p95` latency from Langfuse).
- **10 rapid-fire 30-sec topics** (prep 1–2 weeks before interviews): Context engineering & memory · Online evals & LLM-as-judge bias · Model routing & fallbacks · Guardrails & PII/prompt injection · Prompt/model versioning · Agent vs. workflow · RAG vs. fine-tuning vs. long context · Hallucination & abstention · Cost levers · Evaluating agents (trajectory & retry budgets).
