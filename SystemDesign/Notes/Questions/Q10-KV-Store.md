# System Design Q#10: Distributed Key-Value Store (Dynamo / Cassandra-Style)

## 1. Problem Scope & Mental Model
* **Design Boundary:** Unlike product-design interviews (where Cassandra is a black-box database behind a FastAPI tier), **Q#10 designs the storage engine cluster itself** (`Client / Token-Aware SDK -> Any KV Node (Coordinator) -> Peer Replicas`).
* **Interview Focus Split:** Spend **~80%** of your time on the **distributed layer** (Partitioning, Replication, Tunable Quorums, Failure Handling) and **~15%** on a concise summary of the **single-node LSM-Tree storage engine** (`WAL + MemTable -> SSTables`).

---

## 2. Requirements & Back-of-the-Envelope Estimation
### Functional Requirements
* `PUT /api/v1/entity/{key}` (or `set(key, value, ttl=None, consistency=...)`): Idempotent upsert with optional TTL expiration.
* `GET /api/v1/entity/{key}` (or `get(key, consistency=...)`): Retrieve the latest value + internal version/timestamp.
* `DELETE /api/v1/entity/{key}` (or `delete(key, consistency=...)`): Logical delete via a **tombstone** marker.

### Non-Functional Requirements
* **Write-Heavy Throughput:** Sustain high writes/sec alongside moderate-to-high reads.
* **High Availability & Horizontal Scalability:** Survive single-node and AZ failures with zero write downtime; add nodes cleanly without massive data reshuffling.
* **Value Size Cap:** Enforce a strict limit (e.g., **≤ 10 KB – 100 KB**). Offload large blobs/images/videos to Object Storage (S3 / Cloudflare R2) and store only metadata/URLs in the KV store.
* **Low Tail Latency (`p95 / p99`) & Tunable Consistency:** Per-request `(W, R)` quorums across **`N = 3` peer replicas** so slow nodes never stall tail latency.

### Quick Capacity Math (Example Baseline)
* `100M writes/day` $\approx 1,150\text{ avg QPS}$ $\rightarrow$ with a **5x peak factor**, peak write load $\approx \mathbf{5,000\text{ QPS}}$.

---

## 3. API Contract

| Operation | Endpoint | Request Details | Success / Error Codes |
| :--- | :--- | :--- | :--- |
| **Upsert** | `PUT /api/v1/entity/{key}` | Body: `{ value, ttl? }`, Header/Param: `consistency` (`ONE` / `QUORUM` / `ALL`) | `200 OK` / `201 Created`, `401`, `403`, `422` (payload > size limit) |
| **Read** | `GET /api/v1/entity/{key}` | Param: `?consistency=QUORUM` | `200 OK` (returns `value` + `ETag`/version), `404 Not Found` |
| **Delete** | `DELETE /api/v1/entity/{key}` | Param: `?consistency=QUORUM` | `204 No Content` (writes a tombstone) |

> **Why `PUT` (Upsert) instead of `POST` + `409 Conflict`?** Enforcing *"fail with 409 if key exists"* requires a read-before-write across replicas, which hurts write-heavy throughput and `p99` latency. Default to idempotent `PUT` overwrites resolved by timestamp/vector clock.

---

## 4. High-Level Architecture & Data Flow
1. **Cluster Routing (Zero Single Point of Failure):**
   * All nodes are **leaderless peers** connected via a **Gossip protocol** (exchanging ring ownership and node health).
   * **Consistent Hashing with Virtual Nodes (`vnodes`)** maps `hash(key)` onto a circular token ring.
   * Any node (or a **Token-Aware Client SDK**) acts as the **Coordinator**: it hashes `key` (the **Partition Key**), walks clockwise on the ring, and picks the **first `N = 3` distinct physical nodes across distinct Availability Zones (AZs)**.
2. **Single-Node Write & Delete Path (LSM-Tree):**
   * **Write (`PUT`):** Each replica sequentially appends `(key, value, ts, ttl)` to an on-disk **Commit Log (WAL)** for crash durability, then inserts it into a sorted in-memory **MemTable** (RAM).
   * **Flush & Read:** Full MemTables flush asynchronously to disk as immutable **SSTables**, paired with **Bloom Filters** (to skip SSTables missing `key`) and sparse indexes.
   * **Delete & Edits:** Because SSTables are immutable, edits write a newer `(value, ts_new)` entry and `DELETE` writes a **Tombstone** marker. Background **Compaction** merges SSTables, keeping only the highest timestamp and purging expired tombstones/TTLs.
3. **Fast Read Path (`Digest Requests`):**
   * On `GET`, the Coordinator asks **1 closest replica** for the **full value + timestamp**, and asks the other **`R - 1` replicas** only for tiny **MD5/SHA hash digests**. If digests match (99.9% of reads), it returns immediately without transferring extra payloads over the network.

---

## 5. Deep Dives: Consistency, Outages & Edge Cases
### A. Tunable Consistency (`W + R > N`)
* **`W = 1, R = 1` (`N = 3`):** Maximum write throughput and availability (survives 2 dead nodes), eventual consistency. *(Caveat: if the 1 acking node crashes permanently before replicating, that write is lost.)*
* **`W = 2, R = 2` (`LOCAL_QUORUM` on `N = 3`):** Production sweet spot—tolerates **1 dead node/AZ** for both reads and writes while mathematically guaranteeing strong consistency (`2 + 2 > 3`).
* **`W = 1, R = 3` (`N = 3`):** Ultra-fast writes; reads query all 3 replicas (`1 + 3 > 3`) to guarantee reading the latest value.

### B. Sloppy Quorum & Hinted Handoff (Temporary Outages & Trade-offs)
* **How it works:** When home replicas `[B, C]` are down during a `W = 2` write, the Coordinator writes to `Node A` plus the next healthy neighbor **`Node D`**, which stores the write in a separate **Hints log** and replays it once `[B, C]` recover.
* **Critical Trade-off:** Guarantees write availability (`AP`), **but temporarily breaks `W + R > N` strong consistency** until hints replay (because reads only query home replicas `[A, B, C]`). If both `A` and `D` suffer permanent disk loss before handoff, the acknowledged write is lost—use **Strict Quorum** or **Raft/Paxos (`CP`)** when zero data loss is mandatory.

### C. Read Repair, Merkle Trees & Tombstone Resurrection (`gc_grace_seconds`)
* **Read Repair (Active Keys, Async):** If `GET` spots mismatched timestamps (`Node A` has `ts=105`, `Node B` has `ts=100`), the Coordinator **returns `ts=105` immediately** (non-blocking for `p99`) and asynchronously heals `Node B`.
* **Anti-Entropy via Merkle Trees (Cold Keys):** Background jobs compare **Merkle Trees** (hash trees of key ranges) across replicas to detect and sync diverged cold keys in $O(\log K)$ hashes without streaming the entire dataset.
* **Tombstone Resurrection Trap (`gc_grace_seconds`):**
  * *Risk:* If a replica stays offline longer than `gc_grace_seconds` (default **10 days**), healthy nodes purge tombstones during compaction; when the dead node returns, read-repair treats its old data as new and **resurrects deleted records**.
  * *Fix:* Run Merkle Tree anti-entropy repairs well within `gc_grace_seconds`, and bootstrap long-dead nodes from scratch instead of rejoining stale disks.

### D. Hot Partition ("Celebrity Key") Mitigation
* **Write Hotspots:** **Key Salting (`key#0..9`)** splits writes across 10 partitions (30 nodes), trading off a 10-way scatter-gather on reads.
* **Read Hotspots:** Short-TTL **Coordinator local RAM cache** + **request coalescing (singleflight)**; at the app layer, **Redis cache with `SET NX` stampede lock** + **jittered exponential backoff**.

---

## 6. Key Architectural Comparisons (Interview Cheat Sheet)

| Dimension | Distributed KV / Wide-Column (`Cassandra / Dynamo`) | Sharded Relational DB (`Sharded PostgreSQL / Citus`) |
| :--- | :--- | :--- |
| **Replication** | **Leaderless** (`N = 3` peers accept writes; tunable `W + R > N` quorums). | **Single-Leader per Shard** (1 Shard Primary + Read Replicas; no `W+R>N` math). |
| **Routing** | **Peer-to-Peer Gossip** + Token-Aware Client SDK (`vnodes`). | **Smart Proxy** (`Citus / PgCat`) or **Client Shard Map** (`etcd`). |
| **Keys** | **KV:** `Partition Key = key` (with hidden cell `ts`).<br>**Wide-Column:** `((partition_key), clustering_key)` for sorted lists per partition. | `shard_key` (hashed via `vnodes` to pick the shard) + standard SQL Primary/Secondary indexes. |
| **Best Fit** | Massive write ingestion, time-series, sessions, carts, high availability (`AP`). | Financial ledgers (e.g., Razorpay), strict ACID transactions, row locks (`FOR UPDATE`). |
