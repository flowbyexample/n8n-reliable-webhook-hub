// Demo only: what the simulated receiver has processed, so a replay can prove nothing is processed twice.
const first = $('Deliver with retries').first();
const changed = first ? (first.json._ledger_changed || []) : [];
const now = new Date().toISOString();
return [...new Set(changed)].map(k => ({ json: { processed_key: k, processed_at: now, count: 1 } }));
