// Picks what this run does, based on Settings.action (already checked in Check settings).
return [{ json: { action: String($('Settings').first().json.action || '').trim() } }];
