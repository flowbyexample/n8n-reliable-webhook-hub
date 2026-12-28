// Status: what is stored right now, grouped by status, plus the latest audit rows. Reads only; changes nothing.
const rows = $('Load event state').all().map(i => i.json).filter(r => r.event_id);
const by = {};
for (const r of rows) (by[r.status] = by[r.status] || []).push(`${r.event_id} (${r.attempts} tries, last ${r.last_code || '-'})`);
const ledger = $('Load demo ledger').all().map(i => i.json).filter(r => r.processed_key);
const audit = $input.all().map(i => i.json).filter(r => r.event_id).sort((a, b) => String(a.at).localeCompare(String(b.at)));
return [{ json: {
  stored_events: rows.length, by_status: by,
  demo_receiver_processed: ledger.map(r => `${r.processed_key} x${r.count}`),
  audit_rows: audit.length,
  latest_audit: audit.slice(-30).map(r => `${r.at} | run ${r.run_id} ${r.action} | ${r.event_id} | attempt ${r.attempt} | ${r.code || '-'} | ${r.outcome}${r.delay_ms ? ' | wait ' + r.delay_ms + 'ms' : ''} | ${r.note}`),
} }];
