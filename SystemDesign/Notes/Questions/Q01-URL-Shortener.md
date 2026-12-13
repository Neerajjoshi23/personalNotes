# Q#1: URL Shortener (TinyURL / Bitly) — Complete System Design Blueprint

> **Module A Capstone Summary** | Structured with the 6-Step 45-Minute Interview Blueprint (`A1–A7`) + Industry Deep-Dive Checklist

---

## Step 1: Clarify Requirements & Scope (Minutes 0–5)

### Functional Requirements
1. **Shorten URL (`POST /v1/urls`):** Given a valid `long_url`, return a unique, compact short link (`https://sho.rt/aB91kZ`, 7-character Base62 code).
2. **Redirect (`GET /{short_code}`):** Clicking a short URL immediately redirects the user to the original `long_url`.
3. **Custom Aliases (Optional Parameter):** Users can specify a custom slug (e.g., `sho.rt/neeraj-resume`), failing cleanly with `409 Conflict` if already claimed.
4. **Link Expiration (TTL):** Users can set an optional `expires_at` timestamp; expired links return `410 Gone` and are purged asynchronously.
5. **Delete Link (`DELETE /v1/urls/{short_code}`):** Owners can deactivate/delete their short links.
6. **Async Click Analytics (Supporting Feature):** Track click counts, timestamps, and referrer/country metadata without slowing down redirects.

### Non-Functional Requirements (SLOs)
* **Read-Heavy Workload:** `10:1` to `100:1` Read-to-Write ratio (`100M` redirects/day vs. `10M` creations/day).
* **Ultra-Low Redirect Latency:** `p95 < 50 ms` (`p99 < 100 ms`) for `GET /{short_code}`.
* **High Availability:** `99.99%` ("Four Nines" — `< 52.6 min` downtime/year; multi-AZ redundancy + automated failover).
* **Consistency Model:**
  * **Strong Consistency** on short-code/custom-alias creation (zero duplicate codes allowed).
  * **Eventual Consistency** on click analytics and cache invalidation.
* **Security & Abuse Prevention:** Rate limiting per IP/API key, URL format validation, and malicious/phishing URL blocklist checks.

---

## Step 2: Back-of-the-Envelope Estimation (Minutes 5–10)

> **Powers-of-10 Quick Anchors:** `1 Thousand = 10^3` | `1 Million = 10^6` | `1 Billion = 10^9` | `1 Day ≈ 10^5 sec` (`86,400s`) | `1 KB = 10^3 B` | `1 MB = 10^6 B` | `1 GB = 10^9 B` | `1 TB = 10^12 B`

### 1. Traffic (QPS)
* **Daily Reads:** `100M / day` = `10^8 / 10^5` = **`1,000 Read QPS`** (Average)
* **Peak Read QPS (`5x` viral spike):** **`5,000 Read QPS`**
* **Daily Writes:** `10M / day` = `10^7 / 10^5` = **`100 Write QPS`** (Average)
* **Peak Write QPS (`5x`):** **`500 Write QPS`**

### 2. Storage (5-Year Retention)
* **Standard URL Metadata Row (`~500 Bytes`):**
  * `10^7 writes/day × 500 B` = `5 GB/day` → `~1.8 TB/year` → **`~9 TB` over 5 years** (fits on a single vertically scaled Primary DB or 2 shards).
* **Heavy Payload Scenario (`40 KB` rich preview/metadata per link):**
  * `10^7 writes/day × 40 KB` = `400 GB/day` → `~146 TB/year` → **`~730 TB` over 5 years**.
  * *Design Takeaway:* Offload bulky preview metadata/images to **Object Storage (S3 / R2)** and keep only the compact `short_code → long_url` (`~200–500 B`) in PostgreSQL!

### 3. Bandwidth
* **Peak Read Bandwidth (Redirect header ~`500 B`):** `5,000 QPS × 500 B` = **`2.5 MB/s`** (negligible).
* **Peak Read Bandwidth (if serving `40 KB` metadata):** `5,000 QPS × 40 KB` = **`200 MB/s`** (`1.6 Gbps`).

### 4. Redis Cache Memory (80/20 Rule)
* **Hot Working Set (`20%` of `100M` daily reads):** `20M` unique URLs = `2 × 10^7` keys.
* **Per-Entry Size (`short_code` + `long_url` + `expires_at` ≈ `250 B`):**
  * `2 × 10^7 × 250 B` = **`5 GB` raw RAM** → **`~12–15 GB` RAM** with 2.5x Redis data-structure & replication headroom (fits easily on a single Redis node + replica).

### 5. Component Sizing Summary
| Tier | Peak Load | Single-Node Safe Limit | Provisioned Fleet |
| :--- | :--- | :--- | :--- |
| **Load Balancer** | `5,500 RPS` | `50k–100k RPS` | Managed Multi-AZ ALB / Nginx |
| **FastAPI App Pods** | `5,500 RPS` | `1,000–3,000 RPS/pod` | **6–8 stateless pods** across 2+ AZs |
| **Redis Cache** | `5,000 Ops/s` | `50k–100k Ops/s` | **1 Primary + 1 Replica** (`16 GB` RAM) |
| **PgBouncer** | `160–500 conns` | `5,000+ client conns` | Transaction pooling (`100` DB conns) |
| **PostgreSQL** | `500 Write QPS` | `2k–5k Write QPS` | **1 Primary + 1 Standby** (Multi-AZ) |

---

## Step 3: API Contract & Database Schema (Minutes 10–15)

### REST Endpoints

1. **Create Short URL**
   ```http
   POST /v1/urls
   Authorization: Bearer <token>
   Content-Type: application/json

   {
     "long_url": "https://www.example.com/very/long/product/path?ref=campaign",
     "custom_alias": "summer-sale",       // optional (4-30 alphanumeric chars)
     "expires_at": "2026-12-31T23:59:59Z" // optional ISO-8601 UTC timestamp
   }
   ```
   * **`201 Created`** (Header `Location: https://sho.rt/summer-sale`): Returns `{ "short_url": "https://sho.rt/summer-sale", "short_code": "summer-sale", "expires_at": "..." }`.
   * **`409 Conflict`**: `custom_alias` is already taken.
   * **`422 Unprocessable Entity`**: Malformed URL, blocked domain, or `expires_at` in the past.
   * **`401 Unauthorized` / `403 Forbidden` / `429 Too Many Requests`**.

2. **Public Redirect**
   ```http
   GET /{short_code}
   ```
   * **`302 Found`** (Header `Location: <long_url>`, `Cache-Control: no-store`): Browser immediately follows `Location` to destination.
   * **`404 Not Found`**: `short_code` does not exist.
   * **`410 Gone`**: Link existed, but `expires_at < NOW()`.

3. **Delete Short URL**
   ```http
   DELETE /v1/urls/{short_code}
   ```
   * **`204 No Content`**: Deleted from DB and evicted from Redis (`DEL url:{short_code}`).
   * **`403 Forbidden` / `404 Not Found`**.

### PostgreSQL Schema

```sql
CREATE TABLE urls (
    id           BIGINT PRIMARY KEY,               -- Unique ID (Snowflake or DB sequence)
    short_code   VARCHAR(32) UNIQUE NOT NULL,      -- Base62 ('aB91kZ') or custom alias -> B-Tree UNIQUE index
    long_url     TEXT NOT NULL,
    user_id      BIGINT,                           -- Nullable for anonymous creation
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at   TIMESTAMPTZ                       -- NULL = never expires
);

-- Partial index for fast background cleanup of expired links without full-table scans
CREATE INDEX idx_urls_expires_at ON urls (expires_at) WHERE expires_at IS NOT NULL;
```

---

## Step 4: High-Level Architecture & Request Flows (Minutes 15–30)

```text
                        ┌──────────────────────┐
                        │  Redis Cache         │
                        │  (url:{code} -> url) │
                        └──────────▲───────────┘
                                   │ 1. Cache lookup / SET NX lock
┌────────┐   ┌──────┐   ┌──────────┴───────────┐   ┌───────────┐   ┌──────────────────┐
│ Client ├──►│  LB  ├──►│ Stateless FastAPI    ├──►│ PgBouncer ├──►│ PostgreSQL       │
└────────┘   └──────┘   │ Pods (Multi-AZ)      │   └───────────┘   │ Primary+Standby  │
                        └──────────┬───────────┘                   └──────────────────┘
                                   │ 2. Async click event (fire-and-forget)
                                   ▼
                        ┌──────────────────────┐   ┌──────────────────┐   ┌──────────────┐
                        │ Kafka / Redis Stream ├──►│ Analytics Worker ├──►│ ClickHouse / │
                        └──────────────────────┘   └──────────────────┘   │ Analytics DB │
                                                                          └──────────────┘
```

### 1. Write Path (`POST /v1/urls`)
1. Client resolves DNS + TLS and hits the **Load Balancer**, routing to a stateless **FastAPI pod**.
2. FastAPI validates the payload (`long_url` syntax, safe-browsing check, `expires_at > now()`) and checks rate limits in Redis.
3. **Code Generation:**
   * If `custom_alias` is provided → use it directly.
   * Otherwise → obtain a unique 64-bit integer ID and encode it to **Base62** (`7 chars`).
4. FastAPI inserts `(id, short_code, long_url, user_id, expires_at)` via **PgBouncer** into **PostgreSQL Primary** (`UNIQUE` constraint guarantees zero custom-alias races; duplicate throws `409 Conflict`).
5. *(Optional write-through)* Warm Redis with `SET url:{short_code} {long_url} EX min(expires_at - now, 86400)` and return **`201 Created`**.

### 2. Read Path (`GET /{short_code}`)
1. Client hits `GET /{short_code}` → LB → **FastAPI pod**.
2. FastAPI checks **Redis** (`GET url:{short_code}`):
   * **Cache Hit (~90%+):** Check expiry; push click event to **Kafka/Redis Streams** asynchronously (`< 1 ms`); immediately return **`302 Found`** with `Location: <long_url>`.
   * **Cache Miss:** Acquire distributed singleflight lock (`SET lock:{short_code} 1 NX EX 5`), query **PostgreSQL** via PgBouncer:
     * If missing → cache sentinel `"__NULL__"` for `60s` and return **`404 Not Found`**.
     * If `expires_at < NOW()` → return **`410 Gone`**.
     * Otherwise → write to Redis (`TTL = min(expires_at - now, 24h)`), release lock, emit async click event, and return **`302 Found`**.

---

## Step 5: Critical Deep Dives & Interview Checklists (Minutes 30–42)

### 1. `301 Moved Permanently` vs. `302 Found`
| Dimension | `301` (Permanent) | `302` (Temporary — **Our Choice**) |
| :--- | :--- | :--- |
| **Browser Caching** | Cached aggressively on user's device; future clicks bypass our servers. | Not cached; every click hits our FastAPI + Redis tier. |
| **Click Analytics** | **Broken** (misses repeat clicks). | **Accurate** (100% of clicks pass through our server). |
| **Link Deletion / TTL** | **Dangerous** (browsers keep redirecting to deleted/malicious URLs). | **Immediate control** (`404`/`410` enforced instantly). |

### 2. Collision-Free Base62 Short Code Generation
* **Why NOT Random Strings or Truncated MD5/SHA-256?** Even with `62^7 ≈ 3.5 Trillion` combinations, random strings suffer from **Birthday Paradox collisions**, requiring extra `SELECT` checks and retry loops on every write.
* **Why Base62 on Unique Integer IDs Wins:**
  * Alphabet: `0-9` (10) + `a-z` (26) + `A-Z` (26) = **62 characters**.
  * Every unique integer `N` maps **1-to-1** to a unique Base62 string (`N = 100,000,000,000` → `"1L9zO9O"`, 7 chars).
  * **Scaling ID Generation:**
    * *Single DB:* Atomic `BIGSERIAL` sequence.
    * *Distributed / Multi-Shard:* **Snowflake ID** (timestamp + worker ID + sequence) OR **Token Range Service (Zookeeper / Redis `INCRBY 1000`)** where each FastAPI pod reserves blocks of 1,000 IDs in RAM (zero DB round-trips per ID!).
  * **Preventing Enumeration (Predictability):** Scramble/XOR the sequential integer with a secret bitmask before Base62 encoding so competitors cannot guess total link volume from `id=1, 2, 3...`.

### 3. Protecting the Database: Cache Stampede, Penetration & Avalanche
* **Cache Stampede (Thundering Herd on Viral Links):**
  * *Problem:* A viral link (`10,000 QPS`) expires in Redis at `24:00:00`, sending `10,000` simultaneous queries to PostgreSQL.
  * *Fix 1 (Distributed Mutex — `SET NX EX`):* Winner sets `lock:url:{code} NX EX 5`, queries DB once, populates Redis, and deletes the lock; losers sleep `20ms + random jitter` and re-read Redis.
  * *Fix 2 (In-Process Coalescing / Singleflight):* Deduplicate concurrent requests for the same key inside each FastAPI pod's event loop (`asyncio.Future`).
  * *Fix 3 (Probabilistic Early Expiration):* Refresh hot keys slightly before hard TTL expires.
* **Cache Penetration (Non-Existent Key Spam):**
  * *Problem:* Attackers request millions of random fake codes (`GET /zzz9999`), bypassing Redis and hitting Postgres every time.
  * *Fix:* Cache `"__NULL__"` in Redis with a short `60s` TTL + optional **Bloom Filter** in front of DB lookups.
* **Cache Avalanche:**
  * *Problem:* Millions of keys created during a batch import expire at the exact same second.
  * *Fix:* Add random jitter (`+ 0 to 300 seconds`) to every Redis TTL.

### 4. Bonus Edge Cases Interviewers Love to Probe
* **Same Long URL Submitted Twice:** Should two users shortening `https://google.com` get the **same** short code or **different** short codes?
  * *Standard Answer:* **Different short codes** (required if links have per-user ownership, custom TTLs, or per-campaign click analytics!).
* **Expired Link Cleanup:** Passive deletion on read (`if expires_at < now(): return 410`) handles user traffic immediately, while a **background cron worker** deletes expired rows in small batches (`LIMIT 1000`) during off-peak hours using `idx_urls_expires_at` to avoid DB lock spikes.

---

## Step 6: Wrap-Up & Production Readiness (Minutes 42–45)

* **Observability (4 Golden Signals):** Monitor `GET /{short_code}` `p95/p99` latency, Redis cache hit ratio (`target > 90%`), Kafka consumer lag for click analytics, and PgBouncer active connection saturation.
* **Future Scaling Trigger:** Once total active URLs exceed `~10 TB` or Write QPS exceeds `~5,000/s`, partition the `urls` table horizontally by `hash(short_code)` across PostgreSQL shards (or migrate the key-value mapping table to **DynamoDB / Cassandra** since queries are purely point lookups by `short_code`).
