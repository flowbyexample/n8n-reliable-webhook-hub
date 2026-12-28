import os, json, sys
# Usage: build_whh.py out.json [settings overrides as JSON]
OUT = sys.argv[1]; OV = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
js = lambda f: open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'js', f + '.js')).read().strip()
SETTINGS = [  # name, type, value
    ("action", "string", "ingest"), ("demo_batch", "string", "A"), ("demo_mode", "boolean", True), ("target_url", "string", ""),
    ("max_attempts", "number", 4), ("base_delay_ms", "number", 250), ("max_delay_ms", "number", 2000),
    ("max_retry_after_s", "number", 3), ("request_timeout_ms", "number", 5000),
    ("replay_ids", "array", []), ("allow_unknown_outcome_replay", "boolean", False),
    ("table_prefix", "string", "main"), ("confirm_reset", "string", "")]
def sval(t, v):
    if t == "array": return json.dumps(v)
    return v
assign = [{"id": f"s{i}", "name": n, "type": t, "value": sval(t, OV.get(n, v))} for i, (n, t, v) in enumerate(SETTINGS)]
X0 = 0
def node(name, typ, ver, pos, params, **kw):
    d = {"id": "whh-" + name.lower().replace(' ', '-').replace(':', ''), "name": name, "type": typ, "typeVersion": ver, "position": pos, "parameters": params}
    d.update(kw); return d
def code(name, f, pos, **kw): return node(name, "n8n-nodes-base.code", 2, pos, {"jsCode": js(f)}, **kw)
SX = "$('Settings').first().json"
def tname(kind):  # fixed mode namespace first, then the user prefix: demo and live names can never collide
    if kind in ("events", "audit"): return "={{ 'whh_' + (%s.demo_mode ? 'demo' : 'live') + '_' + %s.table_prefix + '_%s' }}" % (SX, SX, kind)
    return "={{ 'whh_demo_' + %s.table_prefix + '_%s' }}" % (SX, kind)
TBL = lambda kind: {"__rl": True, "mode": "name", "value": tname(kind) if not kind.startswith("demo:") else "={{ 'whh_demo_' + %s.table_prefix + '_%s' }}" % (SX, kind[5:])}
def create(name, table, cols, pos):
    return node(name, "n8n-nodes-base.dataTable", 1.1, pos, {"resource": "table", "operation": "create", "tableName": tname(table),
        "columns": {"column": [{"name": c, "type": t} for c, t in cols]}, "options": {"createIfNotExists": True}}, executeOnce=True)
def get_all(name, table, pos):
    return node(name, "n8n-nodes-base.dataTable", 1.1, pos, {"resource": "row", "operation": "get", "dataTableId": TBL(table), "returnAll": True},
                executeOnce=True, alwaysOutputData=True)
def upsert(name, table, key, cols, pos):
    return node(name, "n8n-nodes-base.dataTable", 1.1, pos, {"resource": "row", "operation": "upsert", "dataTableId": TBL(table),
        "matchType": "allConditions", "filters": {"conditions": [{"keyName": key, "condition": "eq", "keyValue": "={{ $json.%s }}" % key}]},
        "columns": {"mappingMode": "defineBelow", "value": {c: "={{ $json.%s }}" % c for c, _ in cols}, "matchingColumns": [], "schema": []}, "options": {}})
def insert(name, table, cols, pos):
    return node(name, "n8n-nodes-base.dataTable", 1.1, pos, {"resource": "row", "operation": "insert", "dataTableId": TBL(table),
        "columns": {"mappingMode": "defineBelow", "value": {c: "={{ $json.%s }}" % c for c, _ in cols}, "matchingColumns": [], "schema": []}, "options": {}})
def clear(name, table, pos):
    return node(name, "n8n-nodes-base.dataTable", 1.1, pos, {"resource": "table", "operation": "clear", "dataTableId": TBL(table)}, executeOnce=True, alwaysOutputData=True)
EV = [("event_id", "string"), ("event_type", "string"), ("payload_hash", "string"), ("status", "string"), ("attempts", "number"), ("last_code", "number"),
      ("last_error", "string"), ("first_seen", "string"), ("updated_at", "string"), ("payload_json", "string"), ("demo_simulate", "string")]
AU = [("event_id", "string"), ("run_id", "string"), ("action", "string"), ("attempt", "number"), ("code", "number"), ("outcome", "string"),
      ("delay_ms", "number"), ("note", "string"), ("at", "string")]
LE = [("processed_key", "string"), ("processed_at", "string"), ("count", "number")]
def rule(v):
    return {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": [{"id": "r-" + v, "leftValue": "={{ $json.action }}", "rightValue": v, "operator": {"type": "string", "operation": "equals"}}],
            "combinator": "and"}, "renameOutput": True, "outputKey": v}
nodes = [
    node("Run demo", "n8n-nodes-base.manualTrigger", 1, [0, 300], {}),
    node("Settings", "n8n-nodes-base.set", 3.4, [220, 300], {"mode": "manual", "assignments": {"assignments": assign}, "options": {}}),
    code("Check settings", "check", [330, 400]),
    create("Ensure events table", "events", EV, [440, 300]),
    create("Ensure audit table", "audit", AU, [660, 300]),
    create("Ensure demo ledger", "ledger", LE, [880, 300]),
    get_all("Load event state", "events", [1100, 300]),
    get_all("Load demo ledger", "ledger", [1320, 300]),
    code("Pick action", "route", [1540, 300]),
    node("Route by action", "n8n-nodes-base.switch", 3.2, [1760, 300], {"rules": {"values": [rule("ingest"), rule("replay"), rule("status"), rule("reset_demo")]},
         "options": {"fallbackOutput": "extra", "renameFallbackOutput": "Unknown"}}),
    code("Incoming events (fictional)", "sample", [2000, 0]),
    code("Validate and dedupe", "validate", [2220, 0]),
    code("Select events to replay", "replay", [2140, 290]),
    code("Deliver with retries", "deliver", [2470, 100]),
    code("Prepare status rows", "rows_events", [2700, -100]),
    upsert("Save event status", "events", "event_id", EV, [2920, -100]),
    code("Prepare audit rows", "rows_audit", [2700, 60]),
    insert("Save audit log", "audit", AU, [2920, 60]),
    code("Prepare demo ledger rows", "rows_ledger", [2700, 220]),
    upsert("Save demo ledger", "ledger", "processed_key", LE, [2920, 220]),
    code("Run report", "report", [2700, 380]),
    get_all("Load audit log", "audit", [2000, 580]),
    code("Status report", "status", [2220, 580]),
    clear("Clear events", "demo:events", [2000, 740]),
    clear("Clear audit", "demo:audit", [2220, 740]),
    clear("Clear demo ledger", "demo:ledger", [2440, 740]),
    code("Reset done", "reset", [2660, 740]),
    code("Unknown action", "unknown", [2000, 920]),
]
OVERVIEW = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overview.md')).read().strip()
def sticky(name, content, pos, w, h, color=7):
    return node(name, "n8n-nodes-base.stickyNote", 1, pos, {"content": content, "width": w, "height": h, "color": color})
nodes += [
    sticky("Overview", OVERVIEW, [-640, 0], 580, 620, 1),
    sticky("Note settings", "## Settings and storage\nSettings holds every option; Check settings validates them before anything is stored. Data Tables are created on the first run: demo and live data use separate names.", [160, 140], 1260, 400),
    sticky("Note route", "## Route\nPick action reads `action` in Settings: ingest new events, replay the failure queue, show status, or reset the demo tables.", [1480, 140], 400, 320),
    sticky("Note ingest", "## Ingest\nFictional events with a fake Authorization header. Validation rejects bad ids, types and payloads, redacts sensitive headers and separates new events from duplicates and conflicts.", [1940, -200], 420, 340),
    sticky("Note replay", "## Replay\nReplays failed_queue events, or only the IDs in `replay_ids`. Delivered events and permanent errors are refused. Unknown outcomes need `allow_unknown_outcome_replay`.", [1940, 160], 420, 300),
    sticky("Note deliver", "## Deliver with retries\nRetries 408, 429, 5xx and connection errors only, with backoff, jitter and Retry-After up to a cap. A 4xx goes to dead_letter, a timeout to unknown_outcome.", [2400, -200], 240, 660),
    sticky("Note save", "## Save and report\nOne status row per event, one audit row per attempt and the demo ledger, then a run report with counts, reasons and what still needs attention.", [2660, -300], 440, 820),
    sticky("Note status", "## Status and reset\n`status` shows stored events and the latest audit rows without changing anything. `reset_demo` empties the demo tables only, and only with `confirm_reset` set to RESET-DEMO.", [1940, 480], 840, 340),
]
c = lambda *ns: [{"node": n, "type": "main", "index": 0} for n in ns]
conn = {
    "Run demo": {"main": [c("Settings")]}, "Settings": {"main": [c("Check settings")]}, "Check settings": {"main": [c("Ensure events table")]},
    "Ensure events table": {"main": [c("Ensure audit table")]}, "Ensure audit table": {"main": [c("Ensure demo ledger")]},
    "Ensure demo ledger": {"main": [c("Load event state")]}, "Load event state": {"main": [c("Load demo ledger")]},
    "Load demo ledger": {"main": [c("Pick action")]}, "Pick action": {"main": [c("Route by action")]},
    "Route by action": {"main": [c("Incoming events (fictional)"), c("Select events to replay"), c("Load audit log"), c("Clear events"), c("Unknown action")]},
    "Incoming events (fictional)": {"main": [c("Validate and dedupe")]}, "Validate and dedupe": {"main": [c("Deliver with retries")]},
    "Select events to replay": {"main": [c("Deliver with retries")]},
    "Deliver with retries": {"main": [c("Prepare status rows", "Prepare audit rows", "Prepare demo ledger rows", "Run report")]},
    "Prepare status rows": {"main": [c("Save event status")]}, "Prepare audit rows": {"main": [c("Save audit log")]},
    "Prepare demo ledger rows": {"main": [c("Save demo ledger")]},
    "Load audit log": {"main": [c("Status report")]},
    "Clear events": {"main": [c("Clear audit")]}, "Clear audit": {"main": [c("Clear demo ledger")]}, "Clear demo ledger": {"main": [c("Reset done")]},
}
wf = {"id": OV.get("_id", "webhookhub01"), "name": "Reliable webhook hub: retry, recover and replay failed events", "nodes": nodes, "connections": conn,
      "settings": {"executionOrder": "v1"}, "active": False, "pinData": {}}
json.dump(wf, open(OUT, "w"), indent=2)
print("ok", OUT, len(nodes), "nodes")
