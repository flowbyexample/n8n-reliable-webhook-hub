// Validates each event, redacts sensitive headers and decides: deliver, duplicate, conflict or invalid.
const S = $('Settings').first().json;
const state = new Map($('Load event state').all().map(i => i.json).filter(r => r.event_id).map(r => [r.event_id, r]));
const SENSITIVE = /^(authorization|proxy-authorization|cookie|set-cookie|x-api-key|api-key|x-auth-token)$/i;
const stable = (v) => Array.isArray(v) ? '[' + v.map(stable).join(',') + ']'
  : v && typeof v === 'object' ? '{' + Object.keys(v).sort().map(k => JSON.stringify(k) + ':' + stable(v[k])).join(',') + '}'
  : JSON.stringify(v);
const fnv = (s) => { let h = 0x811c9dc5; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; } return h.toString(16).padStart(8, '0'); };
const seen = new Map();
const out = [];
for (const item of $input.all()) {
  const raw = item.json || {};
  const errs = [];
  const id = typeof raw.id === 'string' && /^[A-Za-z0-9._:-]{1,100}$/.test(raw.id) ? raw.id : null;
  if (!id) errs.push('missing or invalid id');
  const type = typeof raw.type === 'string' && /^[a-z0-9_]+(\.[a-z0-9_]+)+$/.test(raw.type) ? raw.type : null;
  if (!type) errs.push('missing or invalid type (expected e.g. order.created)');
  const payload = raw.payload && typeof raw.payload === 'object' && !Array.isArray(raw.payload) ? raw.payload : null;
  if (!payload) errs.push('payload must be a JSON object');
  const headers = raw.headers && typeof raw.headers === 'object' ? raw.headers : {};
  const redacted = Object.keys(headers).filter(k => SENSITIVE.test(k));
  const base = { event_id: id || '(missing id)', event_type: type || String(raw.type || ''), redacted_headers: redacted, attempts_before: 0 };
  if (errs.length) { out.push({ json: { ...base, decision: 'invalid', reason: errs.join('; ') } }); continue; }
  const identity = stable({ type, payload });  // the type is part of the identity: same id + other type = conflict
  const hash = fnv(identity) + '-' + identity.length;
  const ev = { ...base, payload, payload_hash: hash, simulate: S.demo_mode ? String(raw._simulate || 'ok') : '', first_seen: new Date().toISOString() };
  if (seen.has(id)) {
    out.push({ json: { ...ev, decision: seen.get(id) === hash ? 'duplicate' : 'conflict', reason: seen.get(id) === hash ? 'same event twice in this batch' : 'same id, different type or payload in this batch' } });
    continue;
  }
  seen.set(id, hash);
  const row = state.get(id);
  if (!row) { out.push({ json: { ...ev, decision: 'deliver', reason: 'new event' } }); continue; }
  if (row.payload_hash !== hash) { out.push({ json: { ...ev, decision: 'conflict', reason: `id already stored with a different type or payload (stored status: ${row.status})` } }); continue; }
  if (row.status === 'delivered') { out.push({ json: { ...ev, decision: 'duplicate', reason: 'already delivered in an earlier run' } }); continue; }
  out.push({ json: { ...ev, decision: 'already_recorded', reason: `already stored with status ${row.status}; use the replay action` } });
}
return out;
