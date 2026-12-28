# Test proof (v1.0.2)

Exact `reliable-webhook-hub.json` imported into a **fresh** self-hosted n8n 2.50.20 instance (new data folder) on 2026-12-28, run with the test harness shipped in `test/`. First run with the exported default settings: success (3 delivered, 1 dead_letter, 1 failed_queue, 1 unknown_outcome, 1 duplicate, 2 invalid).

**Result: 32/32 checks passed**, plus 1 observation (not a pass/fail check).

What is real and what is simulated: every check ran in the real n8n runtime with real Data Tables. In demo mode the *receiver* is simulated inside the workflow. The live HTTP checks send real HTTP requests to a local test server. No external service was contacted.

## Demo receiver (simulated inside the workflow), real n8n runtime

| # | Check | Result | Detail |
|---|---|---|---|
| 1 | success: new event delivered first try | PASS |  |
| 2 | duplicate in same batch skipped | PASS |  |
| 3 | 429 + Retry-After then success | PASS | codes [429, 200], waited 1000 ms (Retry-After 1 s) |
| 4 | 503 twice then success, backoff within cap | PASS | delays [206, 387, 0] |
| 5 | permanent 400: no retry -> dead_letter | PASS |  |
| 6 | retries exhausted -> failure queue | PASS | codes [503, 503, 503, 503] |
| 7 | timeout -> unknown_outcome, not retried | PASS |  |
| 8 | malformed input rejected with reason | PASS | missing or invalid id; missing or invalid type (expected e.g. order.created); payload must be a JSON object |
| 9 | state persisted in data table | PASS | {"delivered": ["evt-1001 (1 tries, last 200)", "evt-1002 (2 tries, last 200)", "evt-1003 (3 tries, last 200)"], "dead_letter": ["evt-1004 (1 tries, last 400)"], "failed_queue": ["evt-1005 (4 tries, last 503)"], "unknown_outcome": ["evt-1006 (1 tries, last -)"]} |
| 10 | duplicate id in a later run skipped | PASS |  |
| 11 | same id, different payload -> conflict, original kept | PASS |  |
| 12 | new event in later run delivered | PASS |  |
| 12b | same id + payload but other event type -> conflict | PASS |  |
| 13 | duplicate ids in replay_ids processed once | PASS |  |
| 13b | default replay afterwards: queue empty, nothing re-sent | PASS |  |
| 14 | unknown outcome not replayed without opt-in | PASS |  |
| 15 | delivered event never replayed (no double processing) | PASS |  |
| 16 | permanent error not replayed | PASS |  |
| 17 | opt-in replay of unknown outcome: receiver dedupes, processed once | PASS | receiver ledger evt-1006 x1 |
| 18 | receiver processed every delivered event exactly once (sequential runs) | PASS | {"evt-1001": "1", "evt-1002": "1", "evt-1003": "1", "evt-1006": "1", "evt-1007": "1", "evt-1005": "1"} |
| 19 | no fake token in stored status, audit or reports | PASS |  |
| 20 | sensitive header detected and redacted, never stored | PASS | 9/9 events flagged; audit rows written: 15 |
| 11b | conflict did not overwrite the stored event | PASS |  |

## Live HTTP to a local test server (`test/mock.py`), real n8n runtime

| # | Check | Result | Detail |
|---|---|---|---|
| L1 | live HTTP: 200/429/503/400/exhausted/timeout handled | PASS | {"evt-1001": "delivered", "evt-1002": "delivered", "evt-1003": "delivered", "evt-1004": "dead_letter", "evt-1005": "failed_queue", "evt-1006": "unknown_outcome"} |
| L2 | live: real Retry-After header respected | PASS | gap 1.00s |
| L3 | live: 400 sent once, Authorization never forwarded | PASS | tries {'evt-1001': 1, 'evt-1002': 2, 'evt-1003': 3, 'evt-1004': 1, 'evt-1005': 4, 'evt-1006': 1} |
| L5 | live: dropped connection after sending -> unknown_outcome, not retried, only a safe error code stored | PASS | evt-1007 / unknown_outcome / tries 1 / ECONNRESET: the receiver may or may not have processed it |
| L4 | live replay: queue recovered, receiver processed each key once | PASS | processed keys ['evt-1001', 'evt-1002', 'evt-1003', 'evt-1005', 'evt-1006'] |

## Safety guards

| # | Check | Result | Detail |
|---|---|---|---|
| G1 | reset is refused in live mode | PASS | reset_demo only works in demo mode. This workflow never clears live tables. [line 7] |
| G2 | demo and live data are separate tables | PASS | live 7 events, demo 6 (unchanged) |
| G4 | unsafe table_prefix (whh_demo) rejected before any table is created | PASS | Settings: table_prefix must be 1-21 lowercase letters or digits, starting with a letter (no underscores). [line 4] / nodes run: ['Run demo', 'Settings', 'Check settings'] |
| G3 | reset without confirm_reset is refused | PASS | To empty the demo tables, set confirm_reset to RESET-DEMO in Settings, run, then clear it again. [line 8] |

## Observation: parallel delivery (known limit)

- Parallel delivery of the same new event (2 runs at once): run A evt-1001: delivered, run B: delivered; audit rows for evt-1001 ok: 2. Both runs delivered the same new event. Data Tables have no locking; a receiver that dedupes on `Idempotency-Key` absorbs this.

## Regression tests added after QA reviews

- 13: `replay_ids` with the same id twice is processed once.
- 12b: same id and payload with a different event type is a conflict, not a duplicate.
- L5: a dropped connection after sending is `unknown_outcome` and is not retried (1 try).
- G1–G3: reset refused in live mode and without `RESET-DEMO`; demo and live tables are separate.
- G4 (v1.0.2): an unsafe prefix (`whh_demo`) is rejected by Check settings before any table is created.
- L5 (v1.0.2): only a safe error code (`ECONNRESET`) is stored, not the raw error text.

## Run report: first ingest (batch A, demo mode)

```json
{
 "run_id": "3",
 "action": "ingest",
 "mode": "demo (built-in receiver, nothing leaves n8n)",
 "counts": {
  "delivered": 3,
  "dead_letter": 1,
  "failed_queue": 1,
  "unknown_outcome": 1,
  "duplicate": 1,
  "invalid": 2
 },
 "retries": 6,
 "events": [
  "evt-1001 | delivered | tries 1 | last 200 | new event",
  "evt-1002 | delivered | tries 2 | last 200 | new event",
  "evt-1003 | delivered | tries 3 | last 200 | new event",
  "evt-1004 | dead_letter | tries 1 | last 400 | permanent error 400: not retried",
  "evt-1005 | failed_queue | tries 4 | last 503 | gave up after 4 attempts (retryable 503)",
  "evt-1006 | unknown_outcome | tries 1 | timeout: the receiver may or may not have processed it",
  "evt-1001 | duplicate | tries 0 | same event twice in this batch",
  "(missing id) | invalid | tries 0 | missing or invalid id",
  "evt-1008 | invalid | tries 0 | missing or invalid type (expected e.g. order.created); payload must be a JSON object"
 ],
 "needs_attention": [
  "evt-1004: dead_letter",
  "evt-1005: failed_queue",
  "evt-1006: unknown_outcome"
 ],
 "next_step": "Set action to \"replay\" and run again to retry the failure queue."
}
```

## Not tested

- n8n 1.x: not supported (its Data Table node cannot create tables).
- n8n 3.x: not available as an npm package in this test setup.
- A crash of n8n in the middle of a run (documented limit: status is saved after the batch).
- A real public webhook trigger, an authenticated receiver, any third-party API.
