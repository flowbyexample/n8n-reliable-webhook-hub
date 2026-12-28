# v1.0.2 (2026-12-28)

Fixes from the second QA review:
- Table names now start with a fixed mode namespace: `whh_demo_<prefix>_…` and `whh_live_<prefix>_…`. `table_prefix` allows only lowercase letters and digits, so demo and live names cannot collide. Default prefix is `main`.
- New **Check settings** step validates the prefix and the reset guard before any table is created or changed.
- Unknown errors are stored as a safe code (`ECONNRESET`, `TIMEOUT`, `UNKNOWN_ERROR`), never as raw error text.
- Package no longer contains Python cache files.
- Tests: 32/32 on fresh n8n 2.50.20, including an unsafe prefix (`whh_demo`) rejected before any table exists.

# v1.0.1 (2026-12-28)

Fixes from QA review:
- `replay_ids` duplicates are ignored (an id is replayed at most once per run).
- Event identity now includes the event type: same id with another type is a conflict.
- `reset_demo` is refused in live mode and needs `confirm_reset = RESET-DEMO`.
- Demo and live data use separate Data Tables (`table_prefix` setting); the workflow never clears live tables.
- Unknown errors and dropped connections after sending are `unknown_outcome` (no automatic retry). Only errors before sending are retried.
- README: corrected claims (no-resend scope, header redaction vs n8n execution history), added the crash-mid-run limit, a diagram and a settings table.
- Tests: 31/31 on fresh n8n 2.50.20, regression tests for each fix; the parallel run is now reported as an observation, not a pass.

# v1.0.0 (2026-12-27)

- First version: validation, dedupe, conflict detection, bounded retries with jitter and Retry-After, persistent status, audit log, safe replay, run report, status and reset actions, demo receiver and live mode.
