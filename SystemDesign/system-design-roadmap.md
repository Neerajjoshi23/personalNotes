# System Design Roadmap (Focused: C++ LLD + AI/Backend HLD)

> **Goal:** Interview-ready for **AI Application / Full-Stack Backend** roles without bloated prep.
> **Order:** Phase 1 LLD (**C++**, your DSA language) → Phase 2 HLD (Core + AI/Edge) → Mocks.
> **Notes & Books:** [`Notes/README.md`](Notes/README.md) (one note per subtopic) · `Books/` (DDIA 1st ed., Alex Xu Vol 1 & 2).
> **Daily rule (30–45 min):** Attempt the question/design yourself for 15 min *first*, then read the breakdown and note what you missed.

---

## Phase 1: LLD (in C++, with optional Python crossover)

Use **C++** (your strongest DSA language — fluency wins in 45-min interviews). Once Week 9/10 FastAPI + LangGraph are done, optionally redo 2–3 backend-relevant ones (**Rate Limiter, LRU/TTL Cache**) in Python.

### Foundations & Patterns
- [x] [L0 C++ OOP for LLD](Notes/LLD/L0-Cpp-OOP-for-LLD.md) — interfaces, virtual destructors, smart pointers, slicing
- [ ] [L1 Delivery](Notes/LLD/L1-Delivery.md) — 45-min flow: requirements → entities → class diagram → code → extend
- [ ] [L2 OOP + SOLID](Notes/LLD/L2-OOP-SOLID.md) — encapsulation, composition over inheritance, SOLID
- [ ] [L3 Patterns](Notes/LLD/L3-Patterns.md) — **Strategy, State, Observer, Factory, Singleton, Builder**, plus **Command, Decorator, Chain of Responsibility**
- [ ] [L4 Concurrency](Notes/LLD/L4-Concurrency.md) — `std::thread`, `mutex`, `condition_variable`, `atomic`, deadlock avoidance

### Core LLD Practice (C++)
- [ ] **Basics:** Tic-Tac-Toe or Connect Four (clean entities, no over-engineering)
- [ ] **Patterns:** Parking Lot (Strategy) · Vending Machine or Elevator (State) · Logging Framework (Chain of Responsibility + Singleton) · Pub-Sub / Notification (Observer) · Splitwise (Strategy)
- [ ] **Concurrency & AI-relevant:** Thread-safe Blocking Queue · **TTL Cache** · **LRU Cache** · **Rate Limiter (class-level)** · BookMyShow (seat-hold race condition)
- [ ] **Mock:** 1 timed 45-min LLD mock in C++

> *Deferred (only if extra time):* Library, ATM, Chess, File System, Amazon Locker.

---

## Phase 2: HLD (Scoped for AI Application & Backend Roles)

### Core Modules (Must-Do)

**Module A: Fundamentals**
- [x] [A1 Delivery framework](Notes/HLD/A-Fundamentals/A1-Delivery-Framework.md)
- [x] [A2 Request flow](Notes/HLD/A-Fundamentals/A2-Request-Flow.md)
- [x] [A3 HTTP versions](Notes/HLD/A-Fundamentals/A3-HTTP-Versions-Networking.md)
- [x] [A4 DNS / CDN / LB / Proxy](Notes/HLD/A-Fundamentals/A4-DNS-CDN-LoadBalancer-Proxy.md)
- [x] [A5 Latency & estimation](Notes/HLD/A-Fundamentals/A5-Latency-Estimation.md)
- [x] [A6 API design](Notes/HLD/A-Fundamentals/A6-API-Design.md)
- [x] [A7 Scaling basics](Notes/HLD/A-Fundamentals/A7-Scaling-Basics.md)
- [x] **Q#1 URL Shortener** ([notes](Notes/Questions/Q01-URL-Shortener.md))

**Module B: Data**
- [x] [B1 Data models & DB choice](Notes/HLD/B-Data/B1-Data-Models-DB-Choice.md)
- [x] [B2 Indexes](Notes/HLD/B-Data/B2-Indexes.md)
- [x] [B3 Transactions & isolation](Notes/HLD/B-Data/B3-Transactions-Isolation.md)
- [x] [B4 Replication](Notes/HLD/B-Data/B4-Replication.md)
- [x] [B5 Sharding](Notes/HLD/B-Data/B5-Sharding.md)
- [x] [B6 Consistent hashing](Notes/HLD/B-Data/B6-Consistent-Hashing.md)
- [x] [B7 CAP & consistency](Notes/HLD/B-Data/B7-CAP-Consistency.md)
- [x] [B8 Encoding & schema evolution](Notes/HLD/B-Data/B8-Encoding-Schema-Evolution.md)
- [x] [B9 Real databases](Notes/HLD/B-Data/B9-Real-Databases.md)
- [x] **Q#10 Distributed KV Store** ([notes](Notes/Questions/Q10-KV-Store.md))
- [x] **Q#22 Unique ID Generator** (Snowflake & UUIDv7, [notes](Notes/Questions/Q22-Unique-ID-Generator.md))

**Module C: Caching & Rate Limiting**
- [ ] [C1 Cache patterns](Notes/HLD/C-Caching/C1-Cache-Patterns.md) (cache-aside, write-through, invalidation)
- [ ] [C2 Redis](Notes/HLD/C-Caching/C2-Redis.md)
- [ ] [C3 Eviction & failure modes](Notes/HLD/C-Caching/C3-Eviction-Failure-Modes.md) (stampede, hot keys)
- [ ] [C4 HTTP / CDN caching](Notes/HLD/C-Caching/C4-HTTP-CDN-Caching.md)
- [ ] **Q#2 Distributed Rate Limiter** (token bucket / sliding window + Redis)

**Module D: Async, Queues & Idempotency**
- [ ] [D1 Queues](Notes/HLD/D-Async/D1-Queues.md) (decoupling, DLQ, back-pressure)
- [ ] [D2 Kafka](Notes/HLD/D-Async/D2-Kafka.md) (partitions, consumer groups, offsets)
- [ ] [D3 Delivery semantics & idempotency](Notes/HLD/D-Async/D3-Delivery-Semantics-Idempotency.md)
- [ ] [D4 Outbox & CDC](Notes/HLD/D-Async/D4-Outbox-CDC.md)
- [ ] [D5 Async request-reply](Notes/HLD/D-Async/D5-Async-Request-Reply.md) (202 + polling/webhooks)
- [ ] **Q#13 Notification System**
- [ ] **Mock 1** (45-min timed on a completed Tier-1 question)

**Module E: Real-Time & Streaming**
- [ ] [E1 Polling / SSE / WebSocket](Notes/HLD/E-Realtime/E1-Polling-SSE-WebSocket.md) *(critical for LLM token streaming)*
- [ ] [E2 Scaling WebSockets](Notes/HLD/E-Realtime/E2-Scaling-WebSockets.md)
- [ ] [E3 Collaborative sync](Notes/HLD/E-Realtime/E3-Collaborative-Sync.md) *(your DrawBoard edge)*
- [ ] **Q#3 Chat (WhatsApp / Slack)**
- [ ] **Q#12 Google Docs / DrawBoard** (walk through your own HLD)
- [ ] **Mock 2**

**Module F (Focused): Blobs & Media**
- [ ] [F1 Object storage & presigned URLs](Notes/HLD/F-Blobs-Fanout/F1-Object-Storage-Presigned-URLs.md)
- [ ] [F2 Video pipeline](Notes/HLD/F-Blobs-Fanout/F2-Video-Pipeline.md) *(for your Zoom/Adobe Connect edge)*
- [ ] **Q#5 Dropbox / Google Drive**
- [ ] **Q#25 Zoom / Meeting Recording** *(your Adobe Connect edge)*

**Module G (Focused): Contention & Correctness**
- [ ] [G1 Locking](Notes/HLD/G-Contention/G1-Locking.md) (pessimistic `FOR UPDATE` vs optimistic version/CAS)
- [ ] [G2 Distributed locks & reservations](Notes/HLD/G-Contention/G2-Distributed-Locks-Reservations.md)
- [ ] [G4 Sagas](Notes/HLD/G-Contention/G4-Sagas.md)
- [ ] **Q#8 Ticket Booking (BookMyShow)** or **Q#16 Payment System**
- [ ] **Mock 3**

**Module I (Focused): Reliability & Ops**
- [ ] [I2 Timeouts, retries, backoff + jitter](Notes/HLD/I-Reliability/I2-Timeouts-Retries-Backoff.md)
- [ ] [I3 Circuit breaker & bulkhead](Notes/HLD/I-Reliability/I3-Circuit-Breaker-Bulkhead.md)
- [ ] [I4 Observability & SLOs](Notes/HLD/I-Reliability/I4-Observability-SLOs.md)
- [ ] [I5 Microservices boundaries](Notes/HLD/I-Reliability/I5-Microservices-Boundaries.md) (monolith-first, API gateway, BFF)
- [ ] **Q#21 Distributed Job Scheduler** (or **Q#19 Online Judge**)

### AI & LLM System Design (2025–2026 High-Frequency)
*(Pair with `llm_enginerring/ai-learning-path.md` Week 11)*
- [ ] [H2 Search](Notes/HLD/H-Geo-Search-Counting/H2-Search.md) (inverted index, BM25, vector/hybrid search)
- [ ] **AI-1 Enterprise RAG with Per-Tenant ACLs** — ingestion queue, chunking, hybrid search (BM25 + HNSW) + reranker, metadata ACL filtering, citations, evals
- [ ] **AI-2 Production AI Agent (Support / Action Agent)** — bounded loops, durable state/checkpoints (LangGraph), HITL approval gate, idempotent tool calls, parameter allowlisting
- [ ] **AI-3 AI Gateway & Guardrails** — semantic caching (Redis), model routing (small → frontier), TPM/RPM rate limits, PII masking, prompt injection & output checks
- [ ] **AI-4 ChatGPT-style Streaming App** — SSE token streaming, async jobs, conversation memory/trimming, fallbacks, cost/latency budgets
- [ ] **AI-5 LLM Eval & CI/CD Pipeline** — golden datasets, offline/online evals, LLM-as-a-judge bias, shadow model migrations, drift tracing
- [ ] **AI-6 Real-Time Copilot / Inline Assistant** — sub-second latency, debouncing, context trimming, prefix/suffix prompting, streaming
- [ ] **Mock 4 & 5** (1 AI system design + 1 classic Tier-1 from memory)

---

## 3. Compact Question Bank (Reference)

### Classic HLD — Tier 1 (Must-Know Patterns)
| # | Question | Core Patterns Tested |
|---|---|---|
| 1 | **URL Shortener** *(done)* | Base62/unique IDs, read-heavy caching, DB choice, 301 vs 302 |
| 2 | **Rate Limiter** | Token bucket / sliding window, Redis atomic ops, API gateway |
| 3 | **Chat (WhatsApp / Slack)** | WebSockets, presence, message ordering, fan-out, offline queue |
| 4 | **News Feed / Twitter** | Fan-out on write vs read, hybrid celebrity handling, feed cache |
| 5 | **Dropbox / Google Drive** | Chunking, dedup, presigned URLs (S3), metadata sync |
| 6 | **YouTube / Netflix** | Upload pipeline, transcoding DAG, HLS/ABR, CDN |
| 7 | **Web Crawler** | Politeness, distributed queues, URL dedup (Bloom filter) |
| 8 | **Ticket Booking (BookMyShow)** | Concurrency/locks (`FOR UPDATE`), reservation TTL, virtual queue |
| 9 | **Uber / Location Search** | Geohash / quadtree, high-frequency location writes, matching |
| 10 | **Distributed KV Store** *(done)* | Consistent hashing, replication, quorum (`W + R > N`), eviction |
| 11 | **Instagram** | News feed + blob storage + CDN |
| 12 | **Google Docs / DrawBoard** *(your edge)* | OT / CRDT, WebSockets, snapshots + op log |

### Classic HLD — High-Value Tier 2 & Personal Edge
| # | Question | Core Patterns Tested |
|---|---|---|
| 13 | **Notification System** | Queues, fan-out, retries, idempotency, user preferences |
| 14 | **Search Autocomplete** | Trie / prefix index, top-K caching, debouncing |
| 15 | **Top-K / Leaderboard** | Stream aggregation, Redis sorted sets, Count-Min Sketch |
| 16 | **Payment System / Wallet** | Idempotency keys, double-entry ledger, sagas, reconciliation |
| 19 | **Online Judge (LeetCode)** | Async job queue, sandboxed workers, rate limits |
| 21 | **Distributed Job Scheduler** | Leader election, leases, at-least-once retries |
| 22 | **Unique ID Generator** | Snowflake IDs, clock skew handling |
| 25 | **Zoom / Meeting Recording** *(your edge)* | WebRTC signaling, SFU scaling, recording → object storage → HLS |

> *Niche / skip unless targeting that company:* Ad Click Aggregator (#20), Flash Sale (#18), Stock Exchange, Google Maps routing, S3 internals.
