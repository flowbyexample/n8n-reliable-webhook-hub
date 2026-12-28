import os, json, time, urllib.request, http.cookiejar, subprocess
BASE = 'http://127.0.0.1:5679'
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def req(path, body=None, method=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), method=method,
                               headers={'Content-Type': 'application/json', 'browser-id': 'whh-test'})
    try: return json.loads(op.open(r, timeout=180).read() or b'{}')
    except urllib.error.HTTPError as e: raise SystemExit(f'{method or "GET"} {path} -> {e.code}: {e.read()[:500]}')
def login(base=None):
    global BASE
    if base: BASE = base
    req('/rest/login', {'emailOrLdapLoginId': os.environ['N8N_EMAIL'], 'password': os.environ['N8N_PASSWORD']})
def unflat(arr):
    seen = {}
    def rev(v):
        if isinstance(v, str) and v.isdigit(): return walk(int(v))
        if isinstance(v, (list, dict)): return fix(v)
        return v
    def walk(i):
        if i in seen: return seen[i]
        v = arr[i]
        if isinstance(v, list): out = []; seen[i] = out; out.extend(rev(x) for x in v); return out
        if isinstance(v, dict): out = {}; seen[i] = out; out.update({k: rev(x) for k, x in v.items()}); return out
        seen[i] = v; return v
    def fix(v): return [rev(x) for x in v] if isinstance(v, list) else {k: rev(x) for k, x in v.items()}
    return walk(0)
def deploy(overrides, wid='webhookhub01'):
    ov = dict(overrides); ov['_id'] = wid
    subprocess.run(['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_whh.py'), '/tmp/whh_deploy.json', json.dumps(ov)], check=True, capture_output=True)
    wf = json.load(open('/tmp/whh_deploy.json'))
    try:
        cur = req(f'/rest/workflows/{wid}')['data']
        body = {k: wf[k] for k in ('name', 'nodes', 'connections', 'settings')}; body['versionId'] = cur['versionId']
        req(f'/rest/workflows/{wid}', body, 'PATCH')
    except SystemExit as e:
        if '404' not in str(e): raise
        body = {k: wf[k] for k in ('name', 'nodes', 'connections', 'settings')}; body['id'] = wid
        r = req('/rest/workflows', body, 'POST')
        if r['data']['id'] != wid: return r['data']['id']
    return wid
def start(wid):
    r = req(f'/rest/workflows/{wid}/run', {'triggerToStartFrom': {'name': 'Run demo'}})
    return r['data']['executionId']
def wait(eid):
    for _ in range(600):
        e = req(f'/rest/executions/{eid}')['data']
        if e.get('status') in ('success', 'error', 'crashed', 'canceled'): break
        time.sleep(0.4)
    d = unflat(json.loads(e['data'])) if isinstance(e['data'], str) else e['data']
    return {'id': eid, 'status': e['status'], 'data': d}
def run(wid): return wait(start(wid))
def out(res, node, i=0):
    rd = res['data']['resultData']['runData']
    if node not in rd: return None
    m = rd[node][0].get('data', {}).get('main', [[]])
    return [x['json'] for x in (m[i] or [])]
def err(res):
    e = res['data']['resultData'].get('error'); return e and e.get('message')
