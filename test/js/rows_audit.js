// Audit log: one row per delivery attempt, plus one row for each skipped, refused or invalid event. No headers are stored.
const S = $('Settings').first().json;
const runId = String($execution.id);
const now = new Date().toISOString();
const rows = [];
for (const e of $('Deliver with retries').all().map(i => i.json)) {
  if (e.attempts && e.attempts.length) {
    for (const a of e.attempts) rows.push({ event_id: e.event_id, run_id: runId, action: S.action, attempt: a.attempt, code: a.code, outcome: a.result, delay_ms: a.delay_ms, note: a.result === 'ok' ? e.outcome : a.result === 'retry' ? `retryable ${a.code || 'connection error'}, waiting ${a.delay_ms} ms` : (e.last_error || ''), at: a.at });
  } else if (e.decision !== 'nothing_to_replay') {
    const red = e.redacted_headers && e.redacted_headers.length ? ` (redacted headers: ${e.redacted_headers.join(', ')})` : '';
    rows.push({ event_id: e.event_id, run_id: runId, action: S.action, attempt: 0, code: 0, outcome: e.outcome, delay_ms: 0, note: (e.reason || '') + red, at: now });
  }
}
return rows.map(json => ({ json }));
