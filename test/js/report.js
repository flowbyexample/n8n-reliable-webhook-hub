// Run report: counts per outcome, the reason for every event and what is left in the failure queue.
const S = $('Settings').first().json;
const res = $('Deliver with retries').all().map(i => i.json);
const before = new Map($('Load event state').all().map(i => i.json).filter(r => r.event_id).map(r => [r.event_id, r.status]));
for (const e of res) if (['delivered', 'failed_queue', 'dead_letter', 'unknown_outcome'].includes(e.outcome)) before.set(e.event_id, e.outcome);
const counts = {};
for (const e of res) counts[e.outcome] = (counts[e.outcome] || 0) + 1;
const queue = [...before.entries()].filter(([, s]) => s !== 'delivered').map(([id, s]) => `${id}: ${s}`);
return [{ json: {
  run_id: String($execution.id), action: S.action, mode: S.demo_mode ? 'demo (built-in receiver, nothing leaves n8n)' : 'live: ' + S.target_url,
  counts,
  retries: res.reduce((n, e) => n + (e.attempts || []).filter(a => a.result === 'retry').length, 0),
  events: res.map(e => `${e.event_id} | ${e.outcome} | tries ${e.tries || 0}${e.last_code ? ' | last ' + e.last_code : ''} | ${e.last_error || e.reason || ''}`),
  needs_attention: queue,
  next_step: queue.some(q => q.endsWith('failed_queue')) ? 'Set action to "replay" and run again to retry the failure queue.' : 'Nothing waiting for a replay.',
} }];
