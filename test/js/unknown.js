const a = $('Settings').first().json.action;
throw new Error(`Unknown action "${a}". Use ingest, replay, status or reset_demo.`);
