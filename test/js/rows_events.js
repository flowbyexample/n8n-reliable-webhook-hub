// One status row per delivered or failed event. Duplicates, conflicts and invalid events never overwrite stored rows.
const keep = ['delivered', 'failed_queue', 'dead_letter', 'unknown_outcome'];
const now = new Date().toISOString();
return $('Deliver with retries').all().map(i => i.json).filter(e => keep.includes(e.outcome)).map(e => ({ json: {
  event_id: e.event_id, event_type: e.event_type, payload_hash: e.payload_hash, status: e.outcome,
  attempts: (Number(e.attempts_before) || 0) + (Number(e.tries) || 0), last_code: Number(e.last_code) || 0,
  last_error: e.last_error || '', first_seen: e.first_seen || now, updated_at: now,
  payload_json: JSON.stringify(e.payload ?? null), demo_simulate: e.simulate || '',
} }));
