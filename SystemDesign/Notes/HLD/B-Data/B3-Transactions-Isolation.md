# B3 · Transactions + Isolation: correctness when requests collide

> **Status:** [x] Read the blog · [x] Read the sources · [x] Self-test passed · **Date:** 2026-12-13
> **Used in:** Booking (#8), Payment (#16), Flash sale (#18), E-commerce checkout, inventory, wallets, rate limiter state (#2), any "two users clicked at the same time" follow-up.

---

## Why this topic matters

Most system design diagrams work for one user. Transactions are what make them work for **two users racing**.

- Two people try to book the same seat.
- A payment retry arrives after a timeout.
- A wallet transfer debits one account and credits another.
- A flash sale has 1 item left and 10,000 buyers.

If you cannot explain isolation, locking and idempotent writes, your booking/payment answer is incomplete.

| Problem | Transaction concept |
|---|---|
| Half-written state | atomicity |
| Invalid totals/seat ownership | consistency constraints |
| Racing writes | isolation |
| Crash after commit | durability |
| Stale/concurrent reads | isolation level + locks |

**Interview line:** "The database transaction is my correctness boundary: I use constraints plus a short transaction for the seat/payment invariant, and I move slow side effects like email/webhook to an outbox after commit."

---

## Part 1: ACID, precisely

ACID is often repeated vaguely. Use it precisely.

### Atomicity

All writes in the transaction commit, or none do. It is about **abort on error**, not about concurrency.

Payment example:

```sql
BEGIN;
INSERT INTO ledger_entries (... debit ...);
INSERT INTO ledger_entries (... credit ...);
COMMIT;
```

If the credit insert fails, the debit must roll back.

### Consistency

The database moves from one valid state to another valid state, assuming the transaction code is correct. The DB helps with constraints: primary key, foreign key, unique, check, not null. It does not know your whole business model.

Booking example: a unique constraint on `(show_id, seat_id)` prevents two confirmed bookings for one seat, if modeled correctly.

### Isolation

Concurrent transactions should not interfere in ways the chosen isolation level forbids. This is where anomalies live: dirty reads, lost updates, write skew and phantoms.

### Durability

Once commit returns, data survives crashes according to the database's durability guarantees (WAL/fsync/replication settings). Durability does not mean the data is copied to every replica immediately; that is replication policy ([B4 Replication](B4-Replication.md)).

---

## Part 2: anomalies with booking and payment examples

### Dirty read

A transaction reads another transaction's uncommitted data.

```text
T1: mark seat A7 HELD but not committed
T2: reads A7 as HELD
T1: rolls back
T2: incorrectly tells user A7 is unavailable
```

Postgres does not allow dirty reads even at `READ UNCOMMITTED` (it treats it as Read Committed).

### Dirty write

Two transactions overwrite each other's uncommitted writes. Databases normally prevent this with row locks.

### Read skew / non-repeatable read

A transaction sees different committed values at different times.

```text
T1: reads account A balance = 100
T2: transfers 50 from A to B and commits
T1: reads account B balance = 150
```

T1 sees a state that never existed together. Snapshot isolation/repeatable read fixes this by reading from a consistent snapshot.

### Lost update

Two transactions read the same value, compute a new value, and one overwrites the other.

```text
inventory = 1
T1 reads 1, plans 0
T2 reads 1, plans 0
T1 writes 0 and commits
T2 writes 0 and commits  -- two purchases, inventory only decremented once
```

Fixes:

- atomic update: `UPDATE inventory SET qty = qty - 1 WHERE sku=? AND qty > 0`,
- `SELECT ... FOR UPDATE`,
- optimistic compare-and-set with version,
- serializable isolation.

### Write skew

Two transactions read overlapping data, update different rows, and together violate an invariant.

Doctor/on-call classic; booking version:

```text
Rule: at least one payment method must remain active for a subscription.
T1 reads card+UPI active, disables card.
T2 reads card+UPI active, disables UPI.
Both update different rows and commit.
Result: zero active methods.
```

Row locks on the updated rows may not help because each transaction updates a different row. Fix with serializable isolation, explicit locks on a parent row, or materialize the invariant into a constrained row.

### Phantom

A transaction repeats a predicate query and sees new rows appear/disappear.

```text
T1: SELECT count(*) FROM holds WHERE show_id=7 AND seat_id=A7 AND status='HELD'; -- 0
T2: INSERT hold for A7 and commit
T1: repeats predicate -- 1
```

Serializable isolation or predicate/range locking prevents the dangerous form. Unique constraints often solve specific booking cases better than trying to reason about predicate locks yourself.

---

## Part 3: isolation levels and Postgres specifics

### Read Committed

Each statement sees only committed data as of the start of that statement. Two statements in the same transaction can see different snapshots.

Good for many CRUD apps. Not enough for multi-statement read-check-write invariants unless you lock or use atomic updates.

```sql
BEGIN;
SELECT qty FROM inventory WHERE sku = 'iphone'; -- sees 1
-- another transaction commits here
SELECT qty FROM inventory WHERE sku = 'iphone'; -- may see 0
COMMIT;
```

Postgres default is **Read Committed**.

### Repeatable Read / Snapshot Isolation

The transaction sees a consistent snapshot as of transaction start. This prevents read skew/non-repeatable reads.

In PostgreSQL, `REPEATABLE READ` is snapshot isolation and is stronger than the SQL minimum: it does not allow phantoms in the way the standard table suggests. But snapshot isolation can still allow **write skew**.

### Serializable

The result should be equivalent to some serial order of transactions. PostgreSQL implements Serializable Snapshot Isolation (SSI): it tracks dangerous dependency patterns and aborts one transaction with a serialization failure.

Operational implication: your app must retry serializable transactions.

```text
try transaction
if serialization_failure: retry with backoff/jitter
```

### Postgres isolation table, interview version

| Level in Postgres | Dirty read | Non-repeatable/read skew | Phantom | Write skew |
|---|---|---|---|---|
| Read Uncommitted | Not possible; behaves like Read Committed | possible | possible | possible |
| Read Committed | prevented | possible | possible | possible |
| Repeatable Read | prevented | prevented | prevented in PG snapshot sense | possible |
| Serializable | prevented | prevented | prevented | prevented by abort/retry |

**Interview line:** "In Postgres I won't rely on `READ UNCOMMITTED`; it behaves like Read Committed. For a simple inventory decrement I prefer one atomic conditional update. For a multi-row invariant, I use Serializable or lock a parent row and keep the transaction short."

---

## Part 4: the tools: locks, atomic updates, CAS and constraints

### Atomic conditional update

Best for counters/inventory when the invariant fits one row.

```sql
UPDATE inventory
SET qty = qty - 1
WHERE sku = 'iphone-15' AND qty > 0
RETURNING qty;
```

If zero rows return, sold out. This avoids read-then-write races.

### SELECT ... FOR UPDATE

Locks selected rows until commit. Good when you need to read, run logic, then update the same rows.

```sql
BEGIN;
SELECT * FROM seats
WHERE show_id = 7 AND seat_no = 'A7'
FOR UPDATE;

-- if available, create hold
UPDATE seats
SET status = 'HELD', hold_expires_at = now() + interval '10 minutes'
WHERE show_id = 7 AND seat_no = 'A7';
COMMIT;
```

Keep this transaction short. Do not call payment gateways while holding DB locks. Instead: hold seat with TTL → commit → call payment → confirm in another short transaction.

### Compare-and-set / optimistic locking

Add a version column.

```sql
UPDATE bookings
SET status = 'CONFIRMED', version = version + 1
WHERE id = $1 AND version = $2;
```

If affected rows = 0, someone changed it; reload and retry/return conflict. Good when conflicts are rare.

### Unique constraints as concurrency control

For idempotent payments:

```sql
CREATE UNIQUE INDEX uniq_idempotency
ON payment_requests (merchant_id, idempotency_key);
```

The retry tries the same insert and gets the existing result instead of double-charging.

For bookings, a partial unique index can enforce "only one active/confirmed hold per seat" depending on schema.

### SSI vs explicit locks

- Use **explicit locks/atomic updates** when the invariant is obvious and local.
- Use **Serializable** when the invariant spans predicates/multiple rows and you can handle retries.
- Use **constraints** whenever possible; they are the database's last line of defense.

---

## Part 5: choosing in an interview / cheat sheet

| Scenario | Technique | Why |
|---|---|---|
| Decrement inventory if available | atomic conditional update | one statement, no lost update |
| Book one exact seat | unique constraint + short transaction; optionally `FOR UPDATE` | DB enforces one winner |
| Hold seat then payment | hold row with TTL; commit; payment outside lock; confirm later | avoids long lock during external call |
| Idempotent payment retry | unique idempotency key + transaction | retry returns same result, no double charge |
| Wallet transfer | transaction with immutable ledger entries | debit/credit atomic, auditable |
| Multi-row invariant | Serializable or parent-row lock/materialized constraint | prevents write skew |
| Low-contention profile update | optimistic version CAS | avoids locking unless conflict |
| High-contention flash sale | queue/admission + DB atomic update | protect DB from 10k lock waiters |

### Common interview traps

- Calling a payment gateway inside a DB transaction while holding a seat lock.
- Saying "ACID solves it" without naming the isolation level or anomaly.
- Using Redis locks as the only correctness mechanism for money/seats; DB constraints still need to be authoritative.
- Assuming Repeatable Read prevents every anomaly in every database. Implementations differ.
- Forgetting to retry serializable transactions after aborts.
- Doing read-check-write in application code at Read Committed without a lock/CAS/atomic update.

---

## Self-test (answer out loud first, then open)

<details><summary>1. Which ACID letter is about aborting a half-finished transaction?</summary>

Atomicity. It ensures all writes in a transaction commit or none do. Isolation is the concurrency letter; durability is crash survival after commit.
</details>

<details><summary>2. Two users buy the last item. Both read qty=1, both write qty=0. Name the anomaly and a one-statement fix.</summary>

Lost update / read-check-write race. Fix with `UPDATE inventory SET qty = qty - 1 WHERE sku=? AND qty > 0 RETURNING qty;` and succeed only if a row is returned.
</details>

<details><summary>3. Why is write skew harder than lost update?</summary>

The transactions update different rows, so simple row write conflicts may not detect it. The invariant depends on a predicate or group of rows. Use serializable isolation, parent-row locks, or materialized constraints.
</details>

<details><summary>4. What does Postgres do with Read Uncommitted?</summary>

Postgres treats it as Read Committed; dirty reads are not allowed. Its default isolation level is Read Committed.
</details>

<details><summary>5. What is the operational cost of Serializable in PostgreSQL?</summary>

Postgres SSI may abort a transaction with a serialization failure to preserve serializability. The application must retry the whole transaction, usually with bounded retries/backoff.
</details>

<details><summary>6. When would you use <code>SELECT ... FOR UPDATE</code>?</summary>

When you need to read a row, make a decision, and update that same row while preventing concurrent transactions from changing it until commit. Keep the transaction short.
</details>

<details><summary>7. Why should payment gateway calls not happen inside the seat-locking transaction?</summary>

External calls are slow and unreliable. Holding DB locks during them increases contention, timeouts and deadlocks. Commit a short hold first, call payment outside, then confirm with another short transaction.
</details>

<details><summary>8. How does an idempotency key prevent double payment?</summary>

Store `(merchant_id, idempotency_key)` under a unique constraint with the request/result. Retries use the same key, so they fetch/return the existing result instead of creating a second charge.
</details>

---

## My notes (write from memory after reading)

### 1. ACID Properties Under the Hood
* **Atomicity (*All or Nothing*):** If a multi-step transaction fails partway through, the database rolls back partial changes via Undo Logs / MVCC tuple visibility so invariants never break.
* **Consistency (*Rules Always Hold*):** Schema constraints (`UNIQUE`, `FOREIGN KEY`, `CHECK`) remain valid across every committed transaction.
* **Isolation (*Concurrent Users Don't Corrupt Each Other*):** Governs what intermediate or concurrent changes transactions can observe while running simultaneously.
* **Durability (*Survives Crashes & Power Loss*):** Committed changes are flushed to the **Write-Ahead Log (WAL)** on disk before returning `OK` to the client.

### 2. The Lost Update Anomaly (Read-Modify-Write Race)
* Under PostgreSQL's default **`READ COMMITTED`** isolation level, a standard `SELECT` acquires **no row lock**—it simply reads the latest committed value.
* **How It Fails:**
  1. `Tx A` and `Tx B` both read `balance = 1000` (or `seat_status = 'AVAILABLE'`).
  2. `Tx A` computes `1000 - 300 = 700` in application code, writes `700`, and commits.
  3. `Tx B` computes `1000 + 100 = 1100` from its stale read, writes `1100`, and commits—silently overwriting `Tx A`'s update.

### 3. Preventing Lost Updates: Locking & Atomic Updates

| Strategy | How It Works | Best When... |
| :--- | :--- | :--- |
| **Atomic SQL Update** (`SET balance = balance + 100`) | Pushes the read-modify-write into a single SQL statement; the database serializes row updates internally. | Simple counters/balances where no application-level branching logic is needed between read and write. |
| **Pessimistic Locking** (`SELECT ... FOR UPDATE`) | Acquires an **exclusive row lock** on read. Competing transactions block in a FIFO queue until the lock holder commits or rolls back. | **High contention on the same row** (flash sales, last ticket, hot merchant wallets) where collisions are frequent and retrying is costly. |
| **Optimistic Locking** (`WHERE version = old_ver`) | Reads without locks; updates conditionally (`SET ..., version = version + 1 WHERE id = ? AND version = old_ver`). If `0 rows updated`, retry or abort. | **Low contention per row** (profile edits, document updates) where collisions are rare and holding DB locks across app logic hurts throughput. |

### 4. Production Concurrency Pitfalls & Architectural Fixes

#### A. Preventing Starvation Under Optimistic Locking
* Under heavy contention on a single hot row, optimistic `version` retries can cause slower threads to repeatedly lose and starve.
* **Fixes:**
  1. Switch hot rows to **Pessimistic Locking (`SELECT ... FOR UPDATE`)** so PostgreSQL orders waiters in a fair FIFO queue.
  2. Use **Exponential Backoff + Random Jitter** with a `max_retries` cap to desynchronize competing retries.
  3. Route updates for the same key (e.g., `wallet_id`) to a **Single-Writer Partitioned Queue** (Kafka / actor partition) for lock-free sequential processing.

#### B. Dirty Reads & Premature Side Effects Before `COMMIT`
* **Dirty Read:** Reading uncommitted rows from another transaction that might later `ROLLBACK` (impossible in PostgreSQL, which maps `READ UNCOMMITTED` to `READ COMMITTED`, but possible in SQL Server `WITH (NOLOCK)` or MySQL `READ UNCOMMITTED`).
* **Architectural Rule (Never Mix Uncommitted DB State with External Side Effects):**
  * Never create folders/files, send webhooks, or trigger status pollers before the database transaction has durably committed.
  * **Clean Pattern:** Perform file/folder staging first -> run a short atomic DB `UPDATE ... SET status = 'COMPLETED'; COMMIT;` -> let pollers query committed rows via `READ COMMITTED`.

### 5. How PostgreSQL Implements MVCC (`xmin` & `xmax`)
* PostgreSQL never overwrites rows in-place; updates insert a new row version (**tuple**) on the Heap page:
  * **`xmin`:** Transaction ID that created this tuple version.
  * **`xmax`:** Transaction ID that updated/deleted this tuple version (`0` if still active).
* When `Tx 105` updates a row and has not committed yet, a concurrent reader (`Tx 106`) ignores the uncommitted tuple (`xmin = 105`) and reads the prior committed version (`xmin = 100, xmax = 105`).
* **Result:** Readers **never block** writers, writers **never block** readers, and Dirty Reads are prevented without read locks.

### 6. Isolation Levels Comparison

| Isolation Level | Snapshot Behavior | Prevents Dirty Read? | Prevents Non-Repeatable Read & Lost Update? | Prevents Write Skew & Phantom Reads? |
| :--- | :--- | :---: | :---: | :---: |
| **`READ COMMITTED`** *(Postgres Default)* | Takes a fresh MVCC snapshot **before each query** inside the transaction. | Yes | No | No |
| **`REPEATABLE READ`** *(Snapshot Isolation)* | Takes **one frozen MVCC snapshot** when the transaction begins; aborts concurrent updates to the *same* row. | Yes | Yes | No |
| **`SERIALIZABLE`** *(SSI — Serializable Snapshot Isolation)* | Tracks read predicates (`SIRead` locks) and aborts transactions on read-write dependency cycles at commit time. | Yes | Yes | Yes |

### 7. Write Skew & Phantom Reads

#### A. Write Skew (Multi-Row Invariant Violation)
* **Definition:** Two concurrent transactions under `REPEATABLE READ` read the **same set of rows**, decide it is safe to proceed, and then update **different rows**, breaking a cross-row business rule.
* **Classic Example (On-Call Doctors):** Policy requires `COUNT(on_call = true) >= 1`. Both Dr. Alice and Dr. Bob see `COUNT = 2` under `REPEATABLE READ`; Alice updates Alice's row (`on_call = false`) and Bob updates Bob's row (`on_call = false`). Both commit, leaving **0 doctors on call**.
* **Fixes:** Use **`SERIALIZABLE`** isolation, or lock all checked rows upfront via **`SELECT ... FOR UPDATE`**.

#### B. Phantom Reads (Missing Rows Cannot Be Row-Locked)
* **Definition:** Checking for the *absence* of rows in a range (`SELECT COUNT(*) FROM bookings WHERE room_id = 'A' AND start_time < '11:00' AND end_time > '10:00'`).
* **Why `SELECT ... FOR UPDATE` Fails:** When `COUNT(*) == 0`, there are **zero existing rows to lock**—so two concurrent transactions both see `0` and both `INSERT` overlapping bookings.
* **Fixes:**
  1. **`SERIALIZABLE` (SSI):** Places predicate `SIRead` locks on the queried index range and aborts the second conflicting `INSERT` at commit time (`ERROR: could not serialize access due to read/write dependencies`).
  2. **Schema-Level Exclusion Constraint (PostgreSQL):**
     ```sql
     ALTER TABLE bookings
     ADD CONSTRAINT no_overlapping_bookings
     EXCLUDE USING gist (room_id WITH =, tsrange(start_time, end_time) WITH &&);
     ```

### 8. `UNIQUE` & Partial Unique Indexes as Atomic Concurrency Control

Application-level `SELECT`-then-`INSERT` checks fail under concurrency because two pods can both see "no row yet" simultaneously. Pushing uniqueness into PostgreSQL's B+ Tree makes conflict detection atomic.

#### A. Idempotent Payments
```sql
CREATE UNIQUE INDEX uniq_idempotency
ON payment_requests (merchant_id, idempotency_key);
```
1. **Insert First, Do Not `SELECT` First:** Incoming requests immediately `INSERT` a `'PROCESSING'` row with `(merchant_id, idempotency_key, payload_hash)` and **`COMMIT` it before calling the external payment gateway** (Razorpay/Stripe).
2. **B+ Tree Serialization:** If two identical requests arrive simultaneously, PostgreSQL's B+ Tree blocks the second insert until the first commits, then raises `UniqueViolation` (`23505`).
3. **Deduplication Lookup:** The duplicate handler fetches the existing row, verifies `payload_hash` matches (returning `409/422` on payload mismatch), and either returns the cached `'DONE'` response or instructs the client to wait if still `'PROCESSING'`.

#### B. Partial Unique Indexes for Single Active Holds
```sql
CREATE UNIQUE INDEX uniq_active_seat_hold
ON seat_bookings (show_id, seat_id)
WHERE status IN ('HELD', 'CONFIRMED');
```
* Allows unlimited historical `'EXPIRED'` or `'CANCELLED'` rows for audit trails while guaranteeing at the storage-engine level that **at most one active `'HELD'` or `'CONFIRMED'` booking** can ever exist per `(show_id, seat_id)`.

---

## Sources / read more

| Source | What to read | Where / time |
|---|---|---|
| **DDIA ch 7: Transactions** (1st ed) | Whole chapter up to and including Serializability; this is the conceptual base for anomalies | [PDF p.243](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=243>) |
| ↳ The Slippery Concept of a Transaction | ACID meanings and why transactions are an abstraction over failures | [p.244](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=244>) |
| ↳ Weak Isolation Levels | Read Committed, Snapshot Isolation, lost updates, write skew, phantoms | [p.255](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=255>) |
| ↳ Serializability | actual serial execution, two-phase locking, SSI | [p.273](<../../../Books/DDIA - Martin Kleppmann (1st ed).pdf#page=273>) |
| [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) | Headings verified: 13.2 Transaction Isolation → Read Committed Isolation Level → Repeatable Read Isolation Level → Serializable Isolation Level | ~25 min |
| [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) | Headings verified: 13.3 Explicit Locking → Table-Level Locks → Row-Level Locks → Page-Level Locks → Deadlocks → Advisory Locks; focus on Row-Level Locks for `FOR UPDATE` | ~20 min |

**Connects to:** [B1 Data Models](B1-Data-Models-DB-Choice.md) · [B4 Replication](B4-Replication.md) · [G1 Locking](../G-Contention/G1-Locking.md) · [G2 Distributed locks + reservations](../G-Contention/G2-Distributed-Locks-Reservations.md) · [G5 Ledger](../G-Contention/G5-Ledger-Reconciliation.md)
