// Selects stored events to replay. Only failed_queue by default; never delivered or permanent errors.
const S = $('Settings').first().json;
const rows = new Map($('Load event state').all().map(i => i.json).filter(r => r.event_id).map(r => [r.event_id, r]));
const ids = Array.isArray(S.replay_ids) ? [...new Set(S.replay_ids.map(String))] : [];  // each id at most once
const picked = ids.length ? ids.map(id => rows.get(id) || { event_id: id, _missing: true })
  : [...rows.values()].filter(r => r.status === 'failed_queue');
const out = picked.map(r => {
  const base = { event_id: r.event_id, event_type: r.event_type || '', attempts_before: Number(r.attempts) || 0, redacted_headers: [] };
  if (r._missing) return { json: { ...base, decision: 'replay_refused', reason: 'unknown event id' } };
  if (r.status === 'delivered') return { json: { ...base, decision: 'replay_refused', reason: 'already delivered: replaying would process it twice' } };
  if (r.status === 'dead_letter') return { json: { ...base, decision: 'replay_refused', reason: 'permanent error: fix the payload or the receiver first' } };
  if (r.status === 'unknown_outcome' && !S.allow_unknown_outcome_replay)
    return { json: { ...base, decision: 'replay_refused', reason: 'outcome unknown: only replay if the receiver dedupes on Idempotency-Key (set allow_unknown_outcome_replay)' } };
  let payload = null;
  try { payload = JSON.parse(r.payload_json); } catch (e) { return { json: { ...base, decision: 'replay_refused', reason: 'stored payload unreadable' } }; }
  return { json: { ...base, payload, payload_hash: r.payload_hash, first_seen: r.first_seen, simulate: S.demo_mode ? (r.demo_simulate || 'ok') : '', decision: 'deliver', reason: `replay of ${r.status}` } };
});
return out.length ? out : [{ json: { event_id: '-', decision: 'nothing_to_replay', reason: 'no events in the failure queue', attempts_before: 0 } }];
