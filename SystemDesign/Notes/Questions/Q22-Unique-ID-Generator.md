# Q#22: Design a Distributed Unique ID Generator (Snowflake & UUIDv7) — Study Notes

## 1. Requirements
* **Globally Unique:** Zero ID collisions across all servers and data centers.
* **64-Bit Integer (`BIGINT`):** Fits in 8 bytes (compact in primary keys and secondary indexes).
* **Roughly Time-Sortable:** If Event A occurs before Event B, `ID(A) < ID(B)` so databases can sort chronologically by primary key without an extra timestamp index.
* **High Throughput & High Availability:** Generate **100,000+ IDs/sec** with **zero single point of failure** (no central DB bottleneck).

---

## 2. Why Naive Approaches Fail

| Approach | How It Works | Why It Fails at Scale |
| :--- | :--- | :--- |
| **Single DB `AUTO_INCREMENT`** | Central Postgres/MySQL hands out `1, 2, 3...` | **Single point of failure & write bottleneck** at 100k+ IDs/sec; async failover can cause duplicate IDs if old primary accepted un-replicated writes. |
| **Multi-Master `AUTO_INCREMENT` (`step = N`)** | Server 1 generates `1, 3, 5...`; Server 2 generates `2, 4, 6...` | **Not time-ordered** across busy vs. idle servers; adding new servers later breaks step math. |
| **Random `UUIDv4` (128-bit)** | Each pod generates a random 128-bit ID (`550e8400-e29b-...`) | **128 bits** (2x storage bloat); **not time-sortable**; causes **random B-Tree leaf inserts**, cache misses, and frequent 50/50 page splits. |

---

## 3. Twitter Snowflake Architecture (64-Bit Layout)

Each application pod generates IDs locally in memory (~nanoseconds, zero network calls) by packing 4 fields into a 64-bit signed integer:

```text
 0     41 bits                       10 bits              12 bits
┌─┬──────────────────────────────┬────────────────────┬────────────────┐
│0│     Timestamp (ms)           │    Machine ID      │ Sequence No.   │
└─┴──────────────────────────────┴────────────────────┴────────────────┘
 ▲              ▲                          ▲                   ▲
Sign bit   Milliseconds since         5 bits Datacenter   Per-millisecond
(always 0) custom epoch               + 5 bits Worker     counter (0..4095)
```

### Bit-by-Bit Breakdown & Capacity Math
1. **Sign Bit (1 bit):** Always `0` so all IDs are positive `BIGINT` values.
2. **Timestamp (41 bits):** Milliseconds since a **custom epoch** (e.g., `Jan 1, 2026`).
   * $2^{41}\text{ ms} \approx 2.199 \times 10^{12}\text{ ms} \approx \mathbf{69.7\text{ years}}$ of lifespan before overflow.
3. **Machine ID (10 bits):** `5 bits` Datacenter ID (32 DCs) + `5 bits` Worker ID (32 workers/DC) = **2¹⁰ = 1,024 pods**.
   * Assigned at startup via **ZooKeeper / `etcd`** lease (avoid hashing hostnames due to 10-bit birthday-paradox collisions).
4. **Sequence Counter (12 bits):** **2¹² = 4,096 IDs per millisecond** per pod (`0` to `4095`).
   * Resets to `0` every new millisecond; if exhausted within 1 ms, the pod busy-waits until the next millisecond.
* **Total Cluster Throughput:** $1,024\text{ pods} \times 4,096\text{ IDs/ms} \times 1,000\text{ ms/sec} \approx \mathbf{4.19\text{ billion IDs/sec}}$.

---

## 4. Production Edge Case: NTP Clock Drift (`current_ts < last_ts`)

* **What is NTP?** **Network Time Protocol** periodically syncs a server's drifting motherboard clock with atomic clocks. If the local clock ran slightly fast, NTP may step the OS wall clock **backward by a few milliseconds**.
* **Why Custom Epoch Doesn't Prevent It:** Pods compute `os_wall_clock_ms() - CUSTOM_EPOCH_MS`. If `os_wall_clock_ms()` moves backward from `1005` to `1002`, the pod re-enters `ts = 1002` with `sequence = 0` and risks generating **duplicate IDs**.
* **How to Fix It:**
  1. **Small drift (≤ 5 ms):** Wait/sleep until `current_ts >= last_ts`, or anchor wall clock once at boot and advance using a **monotonic clock** (`CLOCK_MONOTONIC` / `steady_clock`), which NTP never moves backward.
  2. **Large drift (> 5 ms):** Throw `ClockMovedBackwardsException`, alert on-call, and mark the pod unhealthy in the load balancer.

---

## 5. Modern Alternative: `UUIDv7` (When 128 Bits Is Acceptable)

If strict 64-bit size is **not** mandatory and you want **zero Machine ID / ZooKeeper setup**, use **UUIDv7** (RFC 9562):

```text
 48 bits                         4 bits   12 bits    2 bits   62 bits
┌───────────────────────────────┬────────┬──────────┬────────┬────────────────┐
│   Unix Timestamp (ms)         │ ver=7  │ rand_a   │ var=10 │    rand_b      │
└───────────────────────────────┴────────┴──────────┴────────┴────────────────┘
```

### Concrete `UUIDv7` Example
Two orders created 2 milliseconds apart look like this:
* Order 1 (`t = 1766455200000 ms`): `019b4891-9a00-73a1-8f2c-4d91e02b1104`
* Order 2 (`t = 1766455200002 ms`): `019b4891-9a02-79b4-a10e-88c3f519d207`

Notice the prefix `019b4891-9a00` $\rightarrow$ `019b4891-9a02` increases monotonically with time:
* **Pros:** Time-sortable, appends cleanly to the rightmost B-Tree leaf page (fixing UUIDv4 fragmentation), and requires **zero Machine ID coordination**.
* **Cons:** **128 bits** (16 bytes) instead of 64 bits (8 bytes).
