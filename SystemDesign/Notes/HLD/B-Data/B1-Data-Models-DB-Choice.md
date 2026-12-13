# B1 · Data Models + DB Choice: pick the shape before the database

> **Status:** [x] Read the blog · [x] Read the sources · [x] Self-test passed · **Date:** 2026-12-12
> **Used in:** URL shortener (#1), Chat (#3), News feed (#4), Booking (#8), KV store (#10), Payment (#16), Post search (#17), Metrics/ad click (#20), basically every HLD question.

---

## Why this topic matters

Most weak HLD answers pick a database by brand name: "Postgres because SQL is consistent" or "Cassandra because it scales". Strong answers pick a **data model** first:

1. What are the entities?
2. What are the access patterns?
3. What invariants must never break?
4. What scale forces a different storage shape?

Only then do they say Postgres, DynamoDB, Cassandra, MongoDB, Elasticsearch, ClickHouse, InfluxDB, Neo4j or Redis.

| Interview pressure | Why DB choice matters |
|---|---|
| Correctness | Payments, bookings and inventory need constraints/transactions. |
| Query shape | Search, graph traversal and time-window metrics need specialised indexes. |
| Scale | A feed or chat message store may outgrow one machine or one SQL index. |
| Evolvability | Product fields change; schemas can help or slow you down. |

**Interview line:** "I'll start with access patterns, not the database product. If the core invariant is money or seat allocation, I bias toward relational transactions; if the core workload is high-volume append/read-by-key, I consider a wide-column or KV model."

---

## Part 1: the six data models you should recognise

A data model is the shape the database exposes to your application. The same product can support multiple models, but interviews usually expect these mental buckets.

| Model | Mental model | Strength | Weakness | Typical products |
|---|---|---|---|---|
| **Relational** | Tables, rows, columns, foreign keys, joins | Integrity, ad-hoc queries, transactions | Sharding and object nesting need work | Postgres, MySQL, SQL Server |
| **Document** | JSON-like documents grouped in collections | Flexible nested objects, fetch aggregate in one read | Joins and cross-document constraints are weaker | MongoDB, Couchbase |
| **Wide-column** | Partition key → ordered rows/columns | Massive writes, range reads within a partition | Query model must be designed upfront | Cassandra, HBase, Bigtable |
| **Key-value** | `key -> opaque value` | Simple, fast lookup, cache/session/state | No rich querying unless you build indexes yourself | Redis, DynamoDB-style access, Memcached |
| **Graph** | Nodes and edges with properties | Deep relationship traversal | Not for high-throughput simple OLTP by default | Neo4j, JanusGraph |
| **Search / time-series** | Inverted index or time-partitioned measurements | Text ranking, filtering, aggregations over time | Usually derived data, not source of truth | Elasticsearch/OpenSearch, ClickHouse, Prometheus, InfluxDB |

### Relational: when relationships and invariants matter

Relational databases are not "old"; they are the default for systems where correctness matters. They give you:

- **Schema-on-write:** bad data is rejected at write time.
- **Constraints:** primary keys, unique constraints, foreign keys, check constraints.
- **Joins:** combine normalized data without duplicating everything.
- **Transactions:** commit multiple changes atomically.

For BookMyShow (#8), payments (#16), user accounts and URL mappings (#1), Postgres is a strong default because you can encode invariants near the data.

```sql
CREATE TABLE bookings (
  id BIGSERIAL PRIMARY KEY,
  show_id BIGINT NOT NULL,
  seat_id BIGINT NOT NULL,
  user_id BIGINT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('HELD', 'CONFIRMED', 'EXPIRED')),
  UNIQUE (show_id, seat_id) -- one active booking row pattern needs partial unique in real Postgres
);
```

### Document: when the aggregate is naturally nested

A document database stores a whole aggregate together. Think user profile, product catalog item, DrawBoard board settings, or a meeting recording metadata object.

```json
{
  "boardId": "b_123",
  "ownerId": "u_7",
  "title": "Architecture sketch",
  "permissions": [
    { "userId": "u_9", "role": "editor" },
    { "userId": "u_10", "role": "viewer" }
  ],
  "createdAt": "2026-09-30T12:00:00Z"
}
```

Fetching the board settings is one read. But if you often ask "show all boards where Neeraj is an editor", the embedded array becomes an indexing/query design issue. If permissions must be strongly consistent across many boards, relational may be simpler.

### Wide-column: when the partition is the product

Wide-column stores are built around **partition key + clustering key**. You design tables per query.

For chat (#3):

```text
partition key: conversation_id
clustering key: message_time DESC, message_id
row: sender_id, text/blob_ref, delivery_state
```

This is excellent for "load the last 50 messages in a conversation". It is not excellent for arbitrary joins like "messages sent by users who work at Adobe and reacted with emoji X" unless you build another table/index.

### Key-value: when the query is exactly one key

Key-value is not a poor version of SQL; it is a deliberate simplification. If your operation is `get(shortCode)` or `get(sessionId)`, a KV store or cache is hard to beat.

For URL shortener (#1):

```text
short_code -> { long_url, owner_id, created_at, expiry, status }
```

If you also need analytics by country, referrer and time, that is not the same KV table. Send click events to a stream/time-series/OLAP path.

### Graph: when the hard query is many-hop relationships

Graph databases shine when the relationship is the data: friends-of-friends, fraud rings, dependency graphs. A social network feed (#4) does **not automatically** need a graph DB; most feed systems precompute/fan-out timelines because the hot path is "show recent posts", not arbitrary graph traversal.

### Search and time-series are usually derived views

Elasticsearch is great for post search (#17) because it builds an inverted index: token → documents. Prometheus/InfluxDB/ClickHouse are great for metrics (#20) because they store time-ordered measurements and aggregate over windows.

But they are often **not** the source of truth. A common design is:

```text
Postgres / Cassandra source of truth
        │
        ├── CDC / event stream
        ▼
Elasticsearch search index or ClickHouse metrics table
```

That connects to [D4 Outbox + CDC](../D-Async/D4-Outbox-CDC.md) later.

---

## Part 2: schema-on-write vs schema-on-read

### Schema-on-write

Relational systems usually validate structure before accepting data.

```text
Client write -> DB checks columns/types/constraints -> commit or reject
```

Benefits:
- Bad data is caught early.
- Queries can rely on a known shape.
- Migrations are explicit and reviewable.
- Constraints protect you from app bugs.

Costs:
- Schema migrations can slow delivery.
- Rapidly changing product fields need careful versioning.
- Very sparse entities can become awkward.

### Schema-on-read

Document/data-lake style systems often allow flexible writes and interpret shape when reading.

```text
Client write -> store JSON/blob -> each reader decides how to interpret it
```

Benefits:
- Easy to add new optional fields.
- Good for semi-structured logs/events.
- Useful when producers evolve independently.

Costs:
- Every reader must handle old/missing/weird fields.
- Data quality bugs surface late.
- Analytics may contain silent type drift (`"42"` vs `42`).

**Interview line:** "For user-generated event logs I can accept schema-on-read and validate downstream. For payments or bookings I want schema-on-write, constraints and transactions because rejecting bad writes early is part of correctness."

### The pragmatic middle

Modern systems mix both:

- Postgres has strong schemas plus `JSONB` for flexible metadata.
- MongoDB supports schema validation and indexes.
- Kafka topics often use Avro/Protobuf schemas even though events are distributed.
- TypeScript apps validate API payloads with Zod/io-ts even when the DB is flexible.

For DrawBoard, the Yjs document updates are semi-structured binary updates, but board metadata, permissions and billing should still be relational.

---

## Part 3: normalisation, denormalisation and joins

### Normalisation: one fact in one place

Normalisation avoids duplicate facts. A `users` table stores the display name once; messages reference `user_id`.

```text
users(id, display_name, avatar_url)
messages(id, conversation_id, sender_id, body, created_at)
```

Pros:
- Update once, visible everywhere.
- Constraints prevent impossible references.
- Storage is smaller.
- Ad-hoc queries stay flexible.

Cons:
- Reads may need joins.
- At high scale, joins across shards become expensive.
- Historical snapshots need extra care: should an old invoice show the user's current name or the name at purchase time?

### Denormalisation: duplicate for read speed

Denormalisation stores a copy to make reads cheap.

```text
feed_items(user_id, post_id, author_name_snapshot, author_avatar_snapshot, text, created_at)
```

Pros:
- One read path is fast.
- Good for feeds, search documents, notification inboxes.
- Lets you precompute expensive joins.

Cons:
- Updates must fan out or tolerate stale copies.
- Backfills/reindexing become operational work.
- Bugs create inconsistent views.

### Joins: not bad, just a trade-off

A join is a way of combining facts at read time. It is perfect when:

- the data fits on one relational cluster,
- the query is indexed,
- the result set is bounded,
- the correctness of one source of truth matters.

It becomes painful when:

- the join crosses shards or services,
- the query scans huge tables,
- the hot path needs sub-10ms latency,
- the relation is many-to-many at huge fan-out.

A strong interview answer does not say "NoSQL has no joins, therefore faster". It says: "I will avoid **distributed joins on the hot path** by denormalising this particular read model."

### Aggregate boundary: the key design question

Ask: what object do I almost always read and write together?

- A product catalog item with variants and attributes? Document can fit.
- A payment ledger with account balances and entries? Relational tables with transactions fit.
- A chat conversation's messages? Wide-column partition by conversation fits.
- A search result? Derived search document fits.

---

## Part 4: choosing in an interview / cheat sheet

### Which DB for which interview question

| Question | Primary store | Supporting stores | Why |
|---|---|---|---|
| URL shortener (#1) | Postgres/MySQL for mappings at moderate scale; KV/DynamoDB-style at massive scale | Redis/CDN cache; analytics event store | Key lookup by short code; relational is fine until scale forces partitioned KV. |
| Chat (#3) | Cassandra/DynamoDB-style wide-column for messages; Postgres for users/workspaces | Redis for presence; object storage for media | Append-heavy, read recent messages by `conversation_id`; metadata needs relational constraints. |
| News feed (#4) | Postgres/Cassandra for posts; denormalized feed store/cache | Redis feed cache; object storage/CDN for media | Feed is a precomputed read model; source post data can be separate. |
| Booking (#8) | Postgres/MySQL | Redis only for cache/holds with DB authority | Seat uniqueness and payment state need transactions/locks/constraints. |
| Payments/wallet (#16) | Relational ledger (Postgres/MySQL) | Kafka/outbox for downstream; cache only for read views | Double-entry ledger and idempotency need durable ACID writes. |
| Metrics/ad clicks (#20) | Time-series/OLAP store (ClickHouse/Druid/Influx/Prometheus-style) | Kafka/Flink stream; object storage archive | High write volume, time-window aggregations, retention/downsampling. |
| Post search (#17) | Source in Postgres/Cassandra; Elasticsearch/OpenSearch index | CDC/outbox into search | Inverted index for text; DB remains source of truth. |
| KV store (#10) | Dynamo/Cassandra/RocksDB-like partitioned KV | Replication/quorum layer | The whole question is building a partitioned KV system. |

### SQL vs NoSQL myths

| Myth | Better version |
|---|---|
| "SQL does not scale." | SQL scales vertically, with replicas, partitioning and sharding; cross-shard joins/transactions are the hard part. |
| "NoSQL is faster." | NoSQL is faster for the access patterns it is designed for; it may be worse for ad-hoc queries and constraints. |
| "NoSQL means no schema." | There is always a schema; it may live in app code, docs, validators or consumers instead of the database. |
| "SQL is strongly consistent, NoSQL is eventually consistent." | Products vary. Postgres has strong transactions; MongoDB has transactions; Cassandra offers tunable consistency; DynamoDB has conditional writes/transactions. |
| "Joins are bad." | Local indexed joins are powerful. Distributed/hot-path joins are what you avoid. |
| "One database should do everything." | Serious systems combine source-of-truth stores with derived caches, search indexes and analytics stores. |

### Common interview traps

- Picking MongoDB because "JSON is flexible" when the core problem is seat/payment correctness.
- Picking Cassandra for payments without explaining idempotency, compare-and-set, ledger design and reconciliation.
- Saying "Elasticsearch database" as the only source of truth for user posts; search indexes are rebuildable derived data.
- Forgetting query direction: a schema designed for `user -> posts` may not answer `post -> comments` cheaply.
- Treating denormalisation as free. Every duplicate copy needs an update/rebuild/staleness story.
- Over-indexing before naming the access patterns. Indexes are part of the model, not decoration.

---

## Self-test (answer out loud first, then open)

<details><summary>1. Why is "which database should I use?" the wrong first question?</summary>

Because the right choice depends on access patterns and invariants. Start with entities, reads, writes, scale, consistency and failure requirements. Only then map to relational, document, KV, wide-column, graph, search or time-series.
</details>

<details><summary>2. Give one case where document storage is better than relational, and one where it is worse.</summary>

Better: a product catalog or board settings object that is usually fetched as one nested aggregate and has flexible optional fields. Worse: bookings/payments where cross-entity constraints, joins and transactions are core requirements.
</details>

<details><summary>3. What is schema-on-read, and what bug does it move from write time to read time?</summary>

Schema-on-read stores flexible data and interprets it when querying. It moves validation/type-shape bugs to readers: missing fields, old versions, strings where numbers were expected, and consumers disagreeing about meaning.
</details>

<details><summary>4. In a chat system, why might messages use a wide-column store while workspace/user data uses Postgres?</summary>

Messages are append-heavy and read by `conversation_id` with time ordering, which maps well to a wide-column partition. Workspace/user data has relationships, permissions and constraints, which are simpler in Postgres.
</details>

<details><summary>5. Normalisation vs denormalisation: what changes operationally?</summary>

Normalisation keeps one fact in one place and joins at read time. Denormalisation duplicates facts for faster reads, so writes/backfills must update multiple copies and readers may see stale data.
</details>

<details><summary>6. Why is Elasticsearch usually not the source of truth?</summary>

Search indexes are derived, optimized for token lookup/ranking and may lag or need rebuilding. Keep canonical posts/products/users in a durable source store, then feed Elasticsearch via CDC/outbox/events.
</details>

<details><summary>7. Which database would you choose for a payment ledger in an interview, and what phrase would you say?</summary>

A relational store such as Postgres/MySQL. Interview phrase: "The ledger is the source of truth, so I want ACID transactions, unique idempotency keys, immutable entries and constraints; caches/search/streams are derived."
</details>

<details><summary>8. What is the practical meaning of "NoSQL has no joins"?</summary>

It usually means the database does not make arbitrary joins cheap or central. You model data around queries, denormalise, maintain secondary views, or join in the application for small bounded cases.
</details>

---

## My notes (write from memory after reading)

### Part 1: How to Think About Data Models First

Saying *"Postgres because it’s reliable"* or *"MongoDB because it’s scalable"* is a shallow interview answer. Every database is built around a **data model**—the mental and physical shape in which your application stores, indexes, and queries data.

Before naming a database product, evaluate **four core questions**:
1. **Data Shape & Relationships:** Is the data deeply interconnected (many-to-many relationships like users, orders, seats, permissions), self-contained nested objects (a product catalog item), or time-ordered streams (chat messages, sensor logs)?
2. **Access Patterns (Read vs. Write Paths):** How do you fetch data? By a single primary key (`GET /urls/{code}`), by a range scan (`last 50 messages in room X`), or by arbitrary ad-hoc filters (`all users in Delhi who bought > 2 items`)?
3. **Invariants & Correctness:** What rules **must never break** even if 1,000 requests hit at the exact same millisecond (e.g., two people booking Seat `A7`, or a wallet balance going negative)?
4. **Scale & Evolution:** Will this fit on a single primary machine (~5–15 TB, <5,000 writes/sec), or will write volume force horizontal partitioning across dozens of nodes?

### Core Data Models & Storage Engine Internals

#### 1. Relational Model (`PostgreSQL`, `MySQL`)
* **Mental & Physical Shape:** Data is normalized into flat tables (rows and columns) linked by Primary Keys and Foreign Keys.
* **Inside a PostgreSQL Node (8 KB Pages & B+ Trees):**
  * Table rows live in **8 KB Heap Pages** on disk (`ctid = (heap_page, slot)`).
  * Separate **B+ Tree Index Pages** (also 8 KB blocks) act like a multi-way balanced search tree ("a train of ~500 sorted keys per 8 KB node" + `N+1` child pointers).
  * **Why B+ Trees beat standard Binary Search Trees (BSTs) on disk:** A BST with 100M rows has height ~27 (27 random disk seeks). With ~500 keys per 8 KB node, a **3-level B+ Tree holds $500^3 = 125\text{ million keys}$**—finding any row in at most **3 page reads** (and top levels stay cached in RAM).
  * Leaf nodes store `(key -> HeapPtr(page, slot))` and are linked in a doubly-linked list for fast range scans (`BETWEEN`).
* **Superpowers (Default System of Record):**
  1. **Storage-Layer Invariants:** `UNIQUE`, `FOREIGN KEY`, `CHECK`, and `NOT NULL` constraints reject invalid data even if application code has a bug.
  2. **Multi-Row ACID Transactions:** Debit Account A, credit Account B, and insert an audit log entry atomically—if any step fails, all roll back.
  3. **Declarative Query Flexibility:** Add an index later and run ad-hoc `JOIN`s or `GROUP BY` reports without rewriting your schema.
* **Where It Struggles:**
  * **Object-Relational Impedance Mismatch:** Reconstructing deeply nested objects across 5+ normalized tables requires multi-table `JOIN`s on every read.
  * **Write Amplification on Random Inserts:** Updating/inserting random keys requires reading the target 8 KB page from disk, potentially triggering **8 KB page splits**, and flushing dirty 8 KB pages back to random disk offsets.
  * **Single-Leader Write Ceiling:** 100% of writes go through one Primary server unless sharded.

#### PostgreSQL MVCC Internals (`UPDATE` / `DELETE`, `VACUUM` & Bloat)
* **Page-Level vs. Tuple-Level Behavior (Resolving the "In-Place" Paradox):**
  * At the **file/page level**, Postgres modifies existing 8 KB Heap and Index pages on disk (unlike LSM-Trees, which only ever write new immutable files).
  * At the **row/tuple level inside an 8 KB page**, Postgres uses **MVCC (Multi-Version Concurrency Control)** and **never overwrites or erases bytes in-place** so concurrent `SELECT` transactions can still read older consistent snapshots:
    * **Hard `DELETE`:** Stamps `xmax = <tx_id>` on the row so newer transactions ignore it, leaving physical **"dead tuples"** inside the 8 KB page.
    * **`UPDATE` = `DELETE` + `INSERT`:** Marks the old tuple dead (`xmax = <tx_id>`) and writes a brand-new row tuple (`xmin = <tx_id>`) in free space.
* **HOT Updates (Heap-Only Tuples):**
  * If you `UPDATE` a column that has **no index on it** (e.g., `status` or `last_login_at`) **and** there is free space on the **same 8 KB heap page**, Postgres chains the old tuple directly to the new tuple inside that page and **skips updating all B+ Tree indexes**.
  * *Design Rule:* Avoid indexing high-churn columns (`view_count`, `updated_at`), as every index on a mutated column disables HOT updates and multiplies write I/O.
* **`VACUUM` vs. `VACUUM FULL` (Why Postgres Disk Space Doesn't Shrink Automatically):**
  * **Standard `VACUUM` (Autovacuum):** Scans pages for dead tuples whose `xmax` is older than all active transactions and marks that space **reusable inside Postgres for future `INSERT`/`UPDATE`s**. **Crucial catch:** Standard `VACUUM` **does NOT return freed space to the OS filesystem**—a 100 GB table after deleting 80 GB still occupies 100 GB on disk (`df -h`), waiting for new rows to reuse those internal slots.
  * **`VACUUM FULL`:** Rewrites the entire table into a brand-new compact file and shrinks the OS file size—**but takes an `ACCESS EXCLUSIVE` lock** (blocking all reads and writes while running). In production, use zero-downtime tools like `pg_repack` instead.
* **Hard `DELETE` vs. Application Soft Delete (`deleted_at`):**
  * **Hard `DELETE`:** Immediately invisible to SQL, frees `UNIQUE` constraints, and internal page space is marked reusable by `VACUUM`. Best for ephemeral state (`seat_locks`, `session_tokens`) and legal PII erasure (DPDP/GDPR).
  * **Soft Delete (`deleted_at`):** Row stays live forever (causes permanent table/index bloat and requires partial unique indexes `WHERE deleted_at IS NULL`), but preserves audit trails and instant recovery. Best for core business records (`bookings`, `invoices`).

#### 2. Document Model (`MongoDB`, `Couchbase`, or `PostgreSQL JSONB`)
* **Mental & Physical Shape:** Stores an entire self-contained aggregate as a single BSON/JSON document on disk.
* **Core Advantage — Data Locality & Schema Flexibility:**
  * Reading one contiguous document requires a single disk seek rather than joining 5 tables.
  * Different records in the same collection can hold varying attributes (e.g., a laptop has `ram_gb`, a t-shirt has `fabric`) without sparse nullable columns.
* **Where It Struggles (The Many-to-Many / Fan-Out Update Trap):**
  * If you embed `artist_name` or `stadium_gate` inside 10,000 event documents and an artist changes or a gate closes, you must update **10,000 separate documents** instead of 1 row.
* **Hybrid Best Practice (`PostgreSQL + JSONB`):**
  * Keep core entities and shared references (`users`, `artists`, `venues`, `payments`) in **normalized relational tables** (single-row updates + ACID), and store flexible, item-specific attributes (`event_metadata JSONB` with a `GIN` index) on the `events` table. You avoid operating a second database cluster while eliminating fan-out updates.

#### 3. Wide-Column Model & LSM-Trees (`Cassandra`, `ScyllaDB`, `Bigtable`)
* **Mental & Physical Shape — 2-Level Sorted Map:**
  ```text
  Partition Key  ──►  Sorted Map of { Clustering Key : { col1: val1, col2: val2, ... } }
  ```
  * **Partition Key (`room_id` / `user_id`):** Consistently hashed to determine **which physical server node** owns that partition bucket.
  * **Clustering Key (`created_at`):** Determines the **exact physical sort order** of rows *inside* that partition on disk.
  * **Hidden Cell `writetime`:** Every individual column cell carries a microsecond write timestamp; if the exact same row/cell is updated across multiple files, **Last-Write-Wins (LWW)** picks the highest `writetime` during reads and compaction.
* **Why Wide-Column Crushes Massive Write-Heavy Workloads (LSM-Tree Internals):**
  1. **Sequential Commit Log + RAM MemTable (Zero Random Disk Seeks):** Writes append sequentially to an on-disk Commit Log (for durability) and insert into an in-memory sorted tree (**MemTable**). Done in microseconds without reading existing disk pages or splitting 8 KB B-Tree nodes.
  2. **Immutable SSTables + Background Compaction:** When the MemTable fills (~64 MB), it flushes sequentially to disk as a read-only **SSTable (Sorted String Table)**. Background compaction merge-sorts SSTables and purges expired/tombstoned entries.
  3. **Leaderless Ring Architecture:** Every node accepts writes simultaneously via consistent hashing—write throughput scales linearly as you add nodes.
  4. **Native TTL:** Expired clickstream/log rows (`USING TTL 2592000`) drop silently during compaction with zero `DELETE` bloat or `VACUUM` overhead.
* **What You Lose (Why It Breaks Payments & Ledgers):**
  * **No Cross-Partition ACID Transactions or `JOIN`s:** Debiting `Sender` on Node 1 and crediting `Recipient` on Node 2 cannot be rolled back atomically if the recipient account is disabled mid-flight.
  * **Read-Before-Write Race Conditions:** Lock-free blind writes + eventual consistency mean two concurrent ₹400 payments against a ₹500 balance can both confirm before reconciling.
  * **Slightly Slower Reads:** Must check MemTable + multiple SSTables (mitigated via in-memory **Bloom Filters**).
  * **Query-Driven Tables Only:** You can only query by your `Partition Key` (and prefix of `Clustering Key`); supporting a second lookup pattern requires maintaining a second denormalized table.

#### 4. PostgreSQL Bottleneck Scaling Ladder (Order of Complexity)
1. **Read Bottleneck?** → Add **Indexes** → Add **Redis Cache** → Add **Postgres Read Replicas**.
2. **Bursty / Non-Critical Writes?** → Decouple via **Message Queue + Async Batch Workers** (batching 500 inserts into 1 transaction cuts WAL/B-Tree overhead 10x–50x).
3. **Single Table Too Huge (>500 GB), Moderate Writes?** → **Declarative Table Partitioning** on the same Postgres instance (e.g., monthly partitions keep active B+ Tree indexes small enough to fit in RAM).
4. **High Writes + Strict Per-Tenant ACID Needed?** → **Horizontal Sharding of PostgreSQL** (e.g., Citus / shard by `tenant_id` or `user_id`—used by Shopify, Figma, Notion).
5. **Extreme Append-Only Write Stream (Logs, Chat, Telemetry) + Simple Key/Range Queries?** → Offload that specific workload to **ScyllaDB / Cassandra** (Polyglot Persistence).

#### 5. PostgreSQL `pg_wal`, RAM (`shared_buffers`), and Read Replica Consistency
* **What Happens on `COMMIT` in PostgreSQL:**
  1. **Modify Page in RAM (`shared_buffers`):** Postgres loads the target 8 KB heap/index page into its RAM buffer pool, updates the row (`status = 'BOOKED'`), and marks that RAM page as **Dirty**.
  2. **Append to WAL (`pg_wal`) & `fsync` to Disk:** Postgres appends the redo log record to the sequential Write-Ahead Log (`pg_wal`) on disk and calls `fsync()`. The moment `pg_wal` is flushed to disk, Postgres returns `COMMIT OK` to your backend.
  3. **Lazy Background Disk Flush (`Checkpointer` / `BGWriter`):** The dirty 8 KB heap data page itself is not immediately written to the main table files on disk—background writers flush dirty pages periodically in batches to avoid random disk I/O spikes. *(If power fails before the heap flush, Postgres replays `pg_wal` on restart so zero committed data is lost.)*
* **Why an Immediate Read on the Primary Always Sees the Fresh Data:**
  * All queries on the Primary read through `shared_buffers` in RAM first—not raw disk files—so a `SELECT` 1 millisecond after `COMMIT` reads the dirty RAM page and immediately sees `BOOKED`.
* **The Read Replica Lag Problem & 4 Production Solutions:**
  * Read Replicas reconstruct state by streaming `pg_wal` records asynchronously over the network. Under load, replication lag (10 ms to a few seconds) can cause a user to refresh immediately after paying and see `AVAILABLE` instead of `BOOKED` (**Read-Your-Own-Writes violation**).
  * **4 Ways to Solve It:**
    1. **Sticky Primary Routing (Time Window):** After any write (`POST`/`PUT`/`DELETE`), set a short cookie/flag (`last_write_ts`) and route that user’s `GET` requests to the **Primary** for the next 3–5 seconds before returning to Read Replicas.
    2. **Return Updated State Directly in the `POST` Response:** Have `POST /bookings` return the full confirmed ticket JSON so the frontend updates state without an immediate `GET`.
    3. **WAL Position Tracking (`LSN`):** Return the commit's Log Sequence Number (`pg_current_wal_lsn()`) to the client; the replica waits until `pg_last_wal_replay_lsn() >= target_lsn` before serving the read.
    4. **Synchronous Replication (`synchronous_commit = on`):** Primary waits for at least one standby replica to confirm WAL receipt before returning `COMMIT OK` (adds network latency to every write—use only for strict financial/compliance tiers).

### Part 2: Specialized Data Models & Schema Design Trade-Offs

#### 1. Key-Value Model (`Redis`, `Memcached`, `DynamoDB pure KV`)
* **Internal Data Structure:** In-memory Hash Table (`O(1)` lookup regardless of dataset size) plus specialized structures like **Sorted Sets (`ZSET`)** backed by a SkipList + Hash Table (`O(log N)` rank updates).
* **Strengths & Limits:** Sub-millisecond (`<1 ms`) latency with zero SQL parsing or disk seeks; cannot filter by value (`WHERE city = 'Delhi'`).
* **Best For:** Hot read caching, session state, sliding-window rate limiters (`INCR` + `EXPIRE`), distributed locks (`SET NX EX`), and real-time leaderboards.

#### 2. Graph Model (`Neo4j`, `Amazon Neptune`)
* **Internal Data Structure — Index-Free Adjacency:** Every node stores direct physical pointers to its connected edges and neighbor nodes. Traversing hops (`User -> Follows -> User -> WorksAt -> Company`) is `O(1)` pointer-chasing per hop, independent of total graph size.
* **Why Postgres Hurts:** 3+ hop recursive `JOIN`s on massive edge tables trigger millions of repeated `O(log N)` B+ Tree index probes.
* **Best For:** Multi-hop social recommendations ("2nd-degree connections at company X"), fraud-ring detection (shared devices/cards), and recursive permission hierarchies.

#### 3. Full-Text Search Model (`Elasticsearch`, `OpenSearch`)
* **Internal Data Structure — Inverted Index + FST + Levenshtein Automaton:**
  * Tokenizes text (`"Apple iPhone 16 Pro Max"` -> `["apple", "iphone", "16", "pro", "max"]`), generates **Edge N-Grams** (`"i"`, `"ip"`, `"iph"`, `"ipho"`) for instant mid-string autocomplete, stores prefix lookups in a RAM **Finite State Transducer (FST)**, and resolves typos (`"iphoen"`) via a **Levenshtein Automaton**.
  * Ranks matches by relevance (**BM25** + popularity boosts) with early top-K termination (**Block-Max WAND**).
* **Why Postgres B-Tree Indexes Fail Here:** A standard B-Tree indexes the entire string left-to-right; `LIKE '%iPhone%'` forces a full table scan, word reordering fails, typos return zero rows, and there is no native BM25 relevance ranking.
* **Architecture Rule:** Elasticsearch is **never** the primary System of Record—keep truth in PostgreSQL and sync asynchronously via **CDC (Debezium) or Kafka workers**.

#### 4. Time-Series Model (`TimescaleDB`, `ClickHouse`, `InfluxDB`)
* **Internal Data Structure:** Time-partitioned chunks storing values **column-by-column** on disk.
* **Why It Shines:** Achieves **10x–20x compression** (Delta-of-Delta timestamp encoding + Gorilla float compression) and prunes 99% of disk chunks during time-window queries (`last 15 minutes`).

#### 5. Normalization vs. Denormalization

| Strategy | Core Mechanism | When to Use |
| :--- | :--- | :--- |
| **Normalize (3NF)** | Single source of truth across linked tables (`users`, `posts`) | **Default choice**, and mandatory for **frequently updated shared fields** (`user.avatar_url`, `product.price`) to avoid multi-row fan-out updates. |
| **Denormalize (Snapshot)** | Copy values directly onto child rows (`order_items.unit_price_at_purchase`) | **Immutable historical records** (invoices, shipping addresses) that **must not change** if a product price or address changes later. |
| **Denormalize (Counter/Feed)** | Store pre-computed aggregates (`posts.likes_count`) | **High read-to-write ratios (100:1)** where joining/counting millions of rows on every read is too slow; update asynchronously via workers/Redis to avoid row-lock contention. |

### Word-for-Word Interview Q&A Bank

#### Q1: *"Why not put everything in PostgreSQL? Why use ScyllaDB/Cassandra for clickstreams or chat?"*
> **Sample Answer:** "PostgreSQL uses B+ Trees and a single Primary node for writes. Updating random keys in a B+ Tree requires reading 8 KB pages, splitting pages, and flushing dirty blocks—and every write still funnels through one Primary server. For 50,000+ append-only events per second, a wide-column store like ScyllaDB uses an **LSM-Tree**—appending sequentially to a commit log and an in-memory MemTable with zero random disk seeks—across a **leaderless ring** where every node accepts writes and native TTL purges old logs without `VACUUM` overhead."

#### Q2: *"Then why not put payments and ticket bookings in ScyllaDB too?"*
> **Sample Answer:** "Because wide-column stores optimize for lock-free appends and partition-local operations—they lack multi-partition ACID transactions and cross-row constraints. In a payment, debiting `Sender` on Shard 1 and crediting `Recipient` on Shard 2 must happen atomically; if the recipient account is disabled mid-flight, ScyllaDB can't automatically roll back the sender's debit, and concurrent blind writes risk double-spending. PostgreSQL enforces `CHECK` and `UNIQUE` constraints with row-level locks and atomic `COMMIT`/`ROLLBACK` across rows."

#### Q3: *"In PostgreSQL, `COMMIT` returns as soon as `pg_wal` is written, before the heap page is flushed to disk. What if a user refreshes immediately—and what if we use Read Replicas?"*
> **Sample Answer:** "On the Primary node, reads check `shared_buffers` in RAM first, so an immediate `SELECT` sees the dirty updated page right away—and `pg_wal` guarantees durability if power fails before the background checkpointer flushes to disk. However, if the `GET` hits an asynchronous **Read Replica**, replication lag can serve stale data. To prevent breaking read-your-own-writes, I either return the updated resource directly in the `POST` response or route that user's reads to the Primary for a short 3–5 second sticky window after any mutation."

#### Q4: *"We have a B-Tree index on `products.title` in Postgres. Why add Elasticsearch for autocomplete?"*
> **Sample Answer:** "A Postgres B-Tree indexes the full string strictly left-to-right, so `LIKE 'Apple%'` uses the index, but searching a middle word like `LIKE '%iPhone%'` triggers a full table scan, typos return zero results, and there’s no relevance ranking. Elasticsearch analyzes text into tokens and **Edge N-Grams** inside an **Inverted Index** backed by an in-memory **Finite State Transducer (FST)** and **Levenshtein Automaton**, giving sub-10ms prefix matching on any word, typo tolerance, and BM25 popularity ranking—synced asynchronously from Postgres via CDC."

#### Q5: *"If we delete 80 GB of old rows in PostgreSQL, why doesn't Linux disk usage drop—and how do we avoid index write amplification on updates?"*
> **Sample Answer:** "Because PostgreSQL uses MVCC: a `DELETE` stamps `xmax` on the row, and standard `VACUUM` only marks those dead tuple slots reusable inside Postgres's existing 8 KB pages—it doesn't shrink the OS file unless you run a table-locking `VACUUM FULL` or `pg_repack`. Similarly, `UPDATE` creates a new tuple version, so we avoid indexing frequently mutated columns like `updated_at` so Postgres can perform **in-page HOT updates** without rewriting every B+ Tree index."

---

## Sources / read more

| Source | What to read | Where / time |
|---|---|---|
| **DDIA ch 2: Data Models and Query Languages** (1st ed) | Whole chapter for relational vs document vs graph; focus on how data models shape query languages | [PDF p.49](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=49>) |
| ↳ Relational Model Versus Document Model | object-relational mismatch, many-to-one/many-to-many relationships, document vs relational trade-offs | [p.50](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=50>) |
| ↳ Query Languages for Data | declarative SQL vs imperative/query APIs; why query planners matter | [p.64](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=64>) |
| ↳ Graph-Like Data Models | property graphs and Cypher-style traversal; read as a preview, not a default choice | [p.71](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=71>) |
| [Hello Interview: Data Modeling](https://www.hellointerview.com/learn/system-design/core-concepts/data-modeling) | Headings verified: Database Model Options → Relational Databases (SQL) → Document Databases → Key-Value Stores → Wide-Column Databases → Graph Databases → Schema Design Fundamentals → Start with Requirements → Entities, Keys & Relationships → Indexing for Access Patterns → Normalization vs Denormalization → Scaling and Sharding → Conclusion | ~35 min |

**Connects to:** [B2 Indexes](B2-Indexes.md) · [B3 Transactions](B3-Transactions-Isolation.md) · [B4 Replication](B4-Replication.md) · [B5 Sharding](B5-Sharding.md) · [H2 Search](../H-Geo-Search-Counting/H2-Search.md) · [H6 Time-series](../H-Geo-Search-Counting/H6-Time-Series.md)
