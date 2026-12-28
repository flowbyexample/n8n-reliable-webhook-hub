# Reliable webhook hub: retry, recover and replay failed events (n8n)

Webhooks fail in boring ways: rate limits, short outages, timeouts and resends. This n8n workflow validates incoming events, delivers each one with bounded retries, stores every event's status and lets you replay failures in a controlled way. Within one instance and one run at a time, an event that is stored as delivered is never sent again by this workflow. See **Limits** for the cases it cannot cover on its own.

Import it and click **Execute**. It runs out of the box: a built-in demo receiver answers with 200, 429 (with Retry-After), 503, 400 and a timeout. No accounts, credentials or API keys.

## How it fits together

```mermaid
flowchart LR
    A[Run demo] --> B[Settings] --> B2[Check settings]
    B2 --> C[(Data Tables<br/>events · audit · demo ledger)]
    C --> D{action}
    D -- ingest --> E[Incoming events] --> F[Validate and dedupe]
    D -- replay --> G[Select events to replay]
    D -- status --> S[Status report]
    D -- reset_demo --> X[Clear demo tables<br/>needs RESET-DEMO]
    F --> H[Deliver with retries]
    G --> H
    H -- 2xx --> I[delivered]
    H -- 408/429/5xx, retries used up --> J[failed_queue]
    H -- other 4xx --> K[dead_letter]
    H -- timeout or unknown error --> L[unknown_outcome]
    I & J & K & L --> M[Save status + audit] --> N[Run report]
    J -. replay .-> G
    L -. replay only with opt-in .-> G
```

## Screenshots

Real runs in self-hosted n8n 2.50.20, demo mode, fictional data (28 Dec 2026, v1.0.1; v1.0.2 shows the same results).

- `docs/hub-canvas.png`: the workflow with its notes.
- `docs/hub-report-ingest.png`: run report after the first batch: delivered after 429/503 retries, a 400 sent to dead_letter, retries used up, a timeout, a duplicate and two invalid events.
- `docs/hub-audit-failures.png`: the audit rows of that run, one row per attempt with the wait times.
- `docs/hub-report-replay.png`: the replay run recovers the queued event and leaves the rest alone.

![Run report](docs/hub-report-ingest.png)

## What it does

| Situation | What happens | Stored status |
|---|---|---|
| Receiver returns 2xx | Delivered | `delivered` |
| 408, 429, 5xx, or a connection error before sending | Retried with exponential backoff and full jitter, up to `max_attempts` | `delivered` or `failed_queue` |
| 429 with `Retry-After` | Waits as asked, up to `max_retry_after_s`; a longer wait goes to the queue | |
| Other 4xx (e.g. 400) | Not retried | `dead_letter` |
| Timeout, dropped connection or any unknown error | Not retried: the receiver may already have processed it | `unknown_outcome` |
| Same id, type and payload again | Skipped (in the same batch or a later run) | unchanged |
| Same id with a different type or payload | Flagged as conflict, original kept | unchanged |
| Missing id, bad type, payload not an object | Rejected with the reason | not stored |

Sensitive headers (Authorization, Cookie, X-Api-Key and similar) are detected, are never written to the Data Tables, audit log or run report, and are never forwarded to the receiver. Every attempt is written to an audit log. Errors are stored as a short code (for example `ECONNRESET` or `UNKNOWN_ERROR`), never as the raw error text. Each request carries `Idempotency-Key: <event id>`.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `action` | `ingest` | `ingest`, `replay`, `status` or `reset_demo` |
| `demo_batch` | `A` | `A` = first delivery; `B` = a later resend with a duplicate, two conflicts and a new event |
| `demo_mode` | `true` | `true` = built-in demo receiver, nothing leaves n8n |
| `target_url` | empty | Your receiver (only used when `demo_mode` is false) |
| `max_attempts` | `4` | Attempts per run (1–10) |
| `base_delay_ms` / `max_delay_ms` | `250` / `2000` | Backoff range; full jitter |
| `max_retry_after_s` | `3` | Longest Retry-After the workflow will wait for |
| `request_timeout_ms` | `5000` | Per request |
| `replay_ids` | `[]` | Empty = replay the whole failure queue; duplicates in the list are ignored |
| `allow_unknown_outcome_replay` | `false` | Only set to true if your receiver dedupes on `Idempotency-Key` |
| `table_prefix` | `main` | Your name for this set of tables: 1–21 lowercase letters or digits, no underscores. Checked before anything is stored |
| `confirm_reset` | empty | Must be `RESET-DEMO` for `reset_demo` to run |

## Actions

- `ingest`: process the events.
- `replay`: retry everything in `failed_queue`, or only the IDs in `replay_ids`. Delivered and `dead_letter` events are refused. `unknown_outcome` events are only replayed with `allow_unknown_outcome_replay`.
- `status`: stored events by status and the latest audit rows. Changes nothing.
- `reset_demo`: empties the demo tables. Refused in live mode and refused unless `confirm_reset` is `RESET-DEMO`.

## Storage

Data Tables are created on the first run and reused. Demo and live data are kept apart:

- Demo mode: `whh_demo_<prefix>_events`, `whh_demo_<prefix>_audit`, `whh_demo_<prefix>_ledger` (what the demo receiver processed).
- Live mode: `whh_live_<prefix>_events`, `whh_live_<prefix>_audit`. The workflow never clears these.

The mode comes before your prefix and the prefix cannot contain underscores, so a demo table name can never equal a live table name. Tables from v1.0.0/v1.0.1 (`whh_events` and similar) are not reused; delete them in n8n if you tried an earlier version.

## Use it with your own receiver

1. Your receiver **must** dedupe on the `Idempotency-Key` header (see Limits).
2. Set `demo_mode` to `false` and `target_url` to your endpoint (http/https).
3. Replace **Incoming events (fictional)** with your trigger, mapped to `id`, `type`, `payload` and optional `headers`. Protect any public webhook with authentication.
4. Test with a staging receiver first.

## Limits (read before production use)

- **Status is saved after the whole batch.** If n8n stops in the middle of a run, events delivered in that run are not yet marked delivered and can be sent again on the next run. This is why the receiver must dedupe on `Idempotency-Key` in live mode.
- **No locking.** Data Tables have no unique constraint or lock. Two runs at the same moment can both deliver the same new event (observed in the tests). Again: receiver-side idempotency, or move the status table to Postgres with a unique key on `event_id`.
- **n8n's own execution history** keeps each node's input and output, including the raw incoming headers, unless you turn off saving execution data or prune it. The redaction above covers this workflow's tables, report and outgoing requests only.
- **Timeouts and unknown errors are never retried automatically**, because the event may already have been processed.
- **Receivers that need authentication** are not supported without editing the Code node. Never put secrets in the Settings node.
- **Small volumes.** The event table is read in full at the start of each run.
- **Retries happen inside one execution.** Longer waits go to the queue.
- The identity hash is FNV-1a over type and payload (change detection, not security).
- **Requires n8n 2.x** with Data Tables (tested on self-hosted 2.50.20). It does not run on 1.x. Not tested on n8n 3.x.

## Tests

`TEST-PROOF.md` lists every check and what was simulated. All checks ran in a real n8n 2.50.20 runtime. "Demo receiver" checks use the receiver simulated inside the workflow; "live HTTP" checks send real HTTP requests to `test/mock.py`, a local test server that returns real status codes, real Retry-After headers and a dropped connection.

Run them yourself against a local test instance only (they reset the demo tables):

```
N8N_EMAIL=... N8N_PASSWORD=... WHH_BASE=http://127.0.0.1:5678 python3 test/tests.py
```

## License

MIT. Sample data is fictional (example.com addresses, fake tokens).
