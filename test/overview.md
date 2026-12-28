## Reliable webhook hub: retry, recover and replay failed events

### How it works
Webhooks fail in boring ways: rate limits, short outages, timeouts and resends. This workflow validates incoming events and delivers each one to a receiver with bounded retries (exponential backoff with jitter, Retry-After respected up to a cap). Every event gets a stored status in n8n Data Tables: delivered, failed_queue, dead_letter (permanent 4xx) or unknown_outcome (timeout or unknown error). Duplicates are skipped, a reused id with a different type or payload is flagged as a conflict, and every attempt goes to an audit log. Failed events can be replayed; events stored as delivered are not replayed.

### Setup
1. No credentials or accounts needed. Click **Execute**: a built-in demo receiver answers with 200, 429, 503, 400 and a timeout.
2. In **Settings**, set `action` to `replay` or `status` and run again (`reset_demo` needs `confirm_reset` = RESET-DEMO). Set `demo_batch` to `B` to simulate a later resend.

### Customization
- Replace **Incoming events (fictional)** with your trigger, mapped to `id`, `type`, `payload` and `headers`.
- Set `demo_mode` to false and `target_url` to your receiver. Each request carries an `Idempotency-Key`.

**Limits:** status is saved after each batch and Data Tables have no locking, so a crash mid-run or two runs at once can resend an event. In live mode your receiver must dedupe on Idempotency-Key. Timeouts are never retried automatically. Built for small volumes. Tested on self-hosted n8n 2.50.20.
