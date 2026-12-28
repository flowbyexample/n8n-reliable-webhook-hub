// Checks Settings before any table is created or changed.
const S = $('Settings').first().json;
const prefix = String(S.table_prefix || '');
if (!/^[a-z][a-z0-9]{0,20}$/.test(prefix)) throw new Error('Settings: table_prefix must be 1-21 lowercase letters or digits, starting with a letter (no underscores).');
const action = String(S.action || '').trim();
if (action === 'reset_demo') {
  if (!S.demo_mode) throw new Error('reset_demo only works in demo mode. This workflow never clears live tables.');
  if (S.confirm_reset !== 'RESET-DEMO') throw new Error('To empty the demo tables, set confirm_reset to RESET-DEMO in Settings, run, then clear it again.');
}
const mode = S.demo_mode ? 'demo' : 'live';
return [{ json: { ok: true, mode, tables: [`whh_${mode}_${prefix}_events`, `whh_${mode}_${prefix}_audit`] } }];
