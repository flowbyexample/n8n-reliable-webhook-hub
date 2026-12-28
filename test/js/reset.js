// Confirms the demo tables were cleared. Live tables have their own names and are never touched.
const p = $('Settings').first().json.table_prefix;
return [{ json: { reset: true, note: `Demo tables whh_demo_${p}_events, whh_demo_${p}_audit and whh_demo_${p}_ledger are empty. Clear confirm_reset and set action back to "ingest".` } }];
