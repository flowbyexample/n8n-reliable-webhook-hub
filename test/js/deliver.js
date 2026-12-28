// Delivers each event with bounded retries: exponential backoff with full jitter, Retry-After respected up to a cap.
// Retries only 408, 429, 5xx and errors before sending. Timeouts and unknown errors are "unknown outcome" and never retried automatically.
const S = $('Settings').first().json;
const helpers = this.helpers;
const maxAttempts = Math.max(1, Math.min(10, Number(S.max_attempts) || 4));
const baseDelay = Math.max(0, Number(S.base_delay_ms) || 250);
const maxDelay = Math.max(baseDelay, Number(S.max_delay_ms) || 2000);
const maxRetryAfter = Math.max(0, Number(S.max_retry_after_s) || 3) * 1000;
const ledger = new Map($('Load demo ledger').all().map(i => i.json).filter(r => r.processed_key).map(r => [r.processed_key, Number(r.count) || 0]));
const ledgerChanged = [];
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const retryAfterMs = (h) => {
  const v = h && (h['retry-after'] ?? h['Retry-After']);
  if (v === undefined || v === null || v === '') return null;
  if (/^\d+$/.test(String(v))) return Number(v) * 1000;
  const t = Date.parse(v); return isNaN(t) ? null : Math.max(0, t - Date.now());
};
// Demo receiver: behaves like an API that dedupes on Idempotency-Key. Replace by setting demo_mode to false.
function demoReceiver(ev, n) {
  const commit = () => {
    if (ledger.has(ev.event_id)) return { status: 200, body: { already_processed: true } };
    ledger.set(ev.event_id, 1); ledgerChanged.push(ev.event_id); return { status: 200, body: { processed: true } };
  };
  switch (ev.simulate) {
    case '429_then_ok': return n === 1 ? { status: 429, headers: { 'retry-after': '1' } } : commit();
    case '503_then_ok': return n <= 2 ? { status: 503 } : commit();
    case 'permanent_400': return { status: 400, body: { error: 'customer_id is required' } };
    case 'down_until_replay': return n <= maxAttempts ? { status: 503 } : commit();
    case 'timeout_after_commit': if (n === 1) { commit(); return { timeout: true }; } return commit();
    case 'slow_retry_after': return { status: 429, headers: { 'retry-after': '120' } };
    default: return commit();
  }
}
async function liveReceiver(ev) {
  try {
    const r = await helpers.httpRequest({
      method: 'POST', url: S.target_url, body: ev.payload, json: true, returnFullResponse: true, ignoreHttpStatusErrors: true,
      timeout: Number(S.request_timeout_ms) || 5000,
      headers: { 'Idempotency-Key': ev.event_id, 'X-Event-Id': ev.event_id, 'X-Event-Type': ev.event_type },
    });
    return { status: r.statusCode, headers: r.headers || {} };
  } catch (e) {
    const code = String(e.code || (e.cause && e.cause.code) || '');
    const msg = String(e.message || '');
    // Only errors that happen before the request is sent are safe to retry. Everything else is treated as "may have been processed".
    // Store only a safe error code, never the raw error text (it can contain URLs, tokens or payload data).
    const safe = /^E[A-Z0-9_]{2,30}$/.test(code) ? code : (/timeout/i.test(msg) ? 'TIMEOUT' : 'UNKNOWN_ERROR');
    if (/^(ECONNREFUSED|ENOTFOUND|EAI_AGAIN|EHOSTUNREACH|ENETUNREACH)$/.test(safe)) return { network: true, error: safe };
    return { timeout: true, error: safe };
  }
}
if (!S.demo_mode && !/^https?:\/\//.test(String(S.target_url || ''))) throw new Error('Settings: set target_url (http/https) or turn demo_mode back on.');
const out = [];
for (const item of $input.all()) {
  const ev = item.json;
  if (ev.decision !== 'deliver') { out.push({ json: { ...ev, outcome: ev.decision, attempts: [], tries: 0 } }); continue; }
  const attempts = [];
  let outcome = 'failed_queue', lastCode = 0, lastError = '';
  for (let a = 1; a <= maxAttempts; a++) {
    const n = ev.attempts_before + a;
    const r = S.demo_mode ? demoReceiver(ev, n) : await liveReceiver(ev);
    const at = new Date().toISOString();
    if (r.timeout) {
      outcome = 'unknown_outcome'; lastCode = 0; lastError = `${r.error || 'timeout'}: the receiver may or may not have processed it`;
      attempts.push({ attempt: n, code: 0, result: 'timeout', delay_ms: 0, at }); break;
    }
    const status = r.status || 0;
    lastCode = status;
    if (status >= 200 && status < 300) { outcome = 'delivered'; lastError = ''; attempts.push({ attempt: n, code: status, result: 'ok', delay_ms: 0, at }); break; }
    const retryable = r.network || status === 408 || status === 429 || status >= 500;
    if (!retryable) { outcome = 'dead_letter'; lastError = `permanent error ${status}: not retried`; attempts.push({ attempt: n, code: status, result: 'permanent', delay_ms: 0, at }); break; }
    lastError = r.network ? `connection error ${r.error}` : `retryable ${status}`;
    if (a === maxAttempts) { attempts.push({ attempt: n, code: status, result: 'gave_up', delay_ms: 0, at }); lastError = `gave up after ${a} attempts (${lastError})`; break; }
    let delay = Math.round(Math.random() * Math.min(maxDelay, baseDelay * 2 ** (a - 1)));
    const ra = retryAfterMs(r.headers);
    if (ra !== null) {
      if (ra > maxRetryAfter) { attempts.push({ attempt: n, code: status, result: 'retry_after_too_long', delay_ms: 0, at }); lastError = `Retry-After ${Math.round(ra / 1000)}s is above max_retry_after_s`; break; }
      delay = Math.max(delay, ra);
    }
    attempts.push({ attempt: n, code: status, result: 'retry', delay_ms: delay, at });
    await sleep(delay);
  }
  out.push({ json: { ...ev, outcome, last_code: lastCode, last_error: lastError, attempts, tries: attempts.length } });
}
return out.map(o => ({ json: { ...o.json, _ledger_changed: ledgerChanged } }));
