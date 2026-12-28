import os, sys, json, time, threading, subprocess, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from lib import *
RESULTS = []; LOG = {}; OBS = []
RESET = {'action': 'reset_demo', 'confirm_reset': 'RESET-DEMO'}
def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), detail)); print(('PASS ' if cond else 'FAIL ') + name + (' | ' + detail if detail else ''), flush=True)
def go(ov, label):
    deploy(ov); r = run(WID); LOG[label] = r
    if r['status'] != 'success': print('RUN ERROR', label, err(r))
    return r
def rep(r): return (out(r, 'Run report') or [{}])[0]
def st(): return (out(go({'action': 'status'}, 'status'), 'Status report') or [{}])[0]
def outcomes(r): return {e.split(' | ')[0] + '#' + str(i): e.split(' | ')[1] for i, e in enumerate(rep(r).get('events', []))}
def oc(r, eid): return [e.split(' | ')[1] for e in rep(r).get('events', []) if e.startswith(eid + ' |')]
import os; login(os.environ.get('WHH_BASE')); WID = deploy(RESET)
# ---------- demo mode ----------
go(RESET, 'reset')
r1 = go({'action': 'ingest', 'demo_batch': 'A'}, 'r1_ingest_A')
check('1 success: new event delivered first try', oc(r1, 'evt-1001')[0] == 'delivered' and 'tries 1 ' in [e for e in rep(r1)['events'] if e.startswith('evt-1001')][0])
check('2 duplicate in same batch skipped', oc(r1, 'evt-1001') == ['delivered', 'duplicate'])
d = out(r1, 'Deliver with retries'); g = {e['event_id']: e for e in d if e['outcome'] != 'duplicate'}
a2 = g['evt-1002']['attempts']
check('3 429 + Retry-After then success', [a['code'] for a in a2] == [429, 200] and a2[0]['delay_ms'] >= 1000, f"codes {[a['code'] for a in a2]}, waited {a2[0]['delay_ms']} ms (Retry-After 1 s)")
a3 = g['evt-1003']['attempts']
check('4 503 twice then success, backoff within cap', [a['code'] for a in a3] == [503, 503, 200] and all(0 <= a['delay_ms'] <= 2000 for a in a3), f"delays {[a['delay_ms'] for a in a3]}")
a4 = g['evt-1004']['attempts']
check('5 permanent 400: no retry -> dead_letter', len(a4) == 1 and g['evt-1004']['outcome'] == 'dead_letter')
a5 = g['evt-1005']['attempts']
check('6 retries exhausted -> failure queue', len(a5) == 4 and g['evt-1005']['outcome'] == 'failed_queue', f"codes {[a['code'] for a in a5]}")
check('7 timeout -> unknown_outcome, not retried', g['evt-1006']['outcome'] == 'unknown_outcome' and len(g['evt-1006']['attempts']) == 1)
inv = [e for e in d if e['outcome'] == 'invalid']
check('8 malformed input rejected with reason', len(inv) == 2 and all(e['reason'] for e in inv), '; '.join(e['reason'] for e in inv))
s1 = st()
check('9 state persisted in data table', sorted(s1['by_status'].keys()) == ['dead_letter', 'delivered', 'failed_queue', 'unknown_outcome'] and s1['stored_events'] == 6, json.dumps(s1['by_status']))
r2 = go({'action': 'ingest', 'demo_batch': 'B'}, 'r2_ingest_B')
check('10 duplicate id in a later run skipped', oc(r2, 'evt-1001') == ['duplicate'])
check('11 same id, different payload -> conflict, original kept', oc(r2, 'evt-1003') == ['conflict'])
check('12 new event in later run delivered', oc(r2, 'evt-1007') == ['delivered'])
check('12b same id + payload but other event type -> conflict', oc(r2, 'evt-1002') == ['conflict'])
r3 = go({'action': 'replay', 'replay_ids': ['evt-1005', 'evt-1005']}, 'r3_replay_dup_ids')
check('13 duplicate ids in replay_ids processed once', [e.split(' | ')[0] for e in rep(r3)['events']] == ['evt-1005'] and oc(r3, 'evt-1005') == ['delivered'])
r3b = go({'action': 'replay'}, 'r3b_replay_default')
check('13b default replay afterwards: queue empty, nothing re-sent', oc(r3b, '-') == ['nothing_to_replay'])
r4 = go({'action': 'replay', 'replay_ids': ['evt-1006', 'evt-1001', 'evt-1004']}, 'r4_replay_unknown_blocked')
check('14 unknown outcome not replayed without opt-in', oc(r4, 'evt-1006') == ['replay_refused'])
check('15 delivered event never replayed (no double processing)', oc(r4, 'evt-1001') == ['replay_refused'])
check('16 permanent error not replayed', oc(r4, 'evt-1004') == ['replay_refused'])
r5 = go({'action': 'replay', 'replay_ids': ['evt-1006'], 'allow_unknown_outcome_replay': True}, 'r5_replay_unknown_optin')
s2 = st()
led = dict(x.split(' x') for x in s2['demo_receiver_processed'])
check('17 opt-in replay of unknown outcome: receiver dedupes, processed once', oc(r5, 'evt-1006') == ['delivered'] and led.get('evt-1006') == '1', f"receiver ledger evt-1006 x{led.get('evt-1006')}")
check('18 receiver processed every delivered event exactly once (sequential runs)', all(v == '1' for v in led.values()) and len(led) == 6, json.dumps(led))
blob = json.dumps(s2) + json.dumps([rep(LOG[k]) for k in LOG if k.startswith('r')])
check('19 no fake token in stored status, audit or reports', 'demo-not-a-real-token' not in blob and 'Bearer' not in blob)
au1 = out(LOG['r1_ingest_A'], 'Prepare audit rows')
red_ev = [e for e in out(LOG['r1_ingest_A'], 'Validate and dedupe') if e.get('redacted_headers') == ['authorization']]
check('20 sensitive header detected and redacted, never stored', len(red_ev) == 9 and any('redacted headers: authorization' in a['note'] for a in au1) and 'demo-not-a-real-token' not in json.dumps(au1), f"{len(red_ev)}/9 events flagged; audit rows written: {len(au1)}")
check('11b conflict did not overwrite the stored event', any(x.startswith('evt-1003 (3 tries') for x in s2['by_status'].get('delivered', [])))
# ---------- parallel duplicate ----------
go(RESET, 'reset2'); deploy({'action': 'ingest', 'demo_batch': 'A'})
e1, e2 = start(WID), start(WID); p1, p2 = wait(e1), wait(e2); LOG['p1'], LOG['p2'] = p1, p2
sp = st()
both = [oc(p, 'evt-1001')[0] for p in (p1, p2)]
OBS.append(('Parallel delivery of the same new event (2 runs at once)', f"run A evt-1001: {both[0]}, run B: {both[1]}; audit rows for evt-1001 ok: {sum(1 for l in sp['latest_audit'] if '| evt-1001 |' in l and '| ok |' in l)}"))
LOG['parallel_status'] = sp
# ---------- live HTTP against local test receiver ----------
mock = subprocess.Popen(['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock.py'), '8765']); time.sleep(1)
try:
    LIVE = {'demo_mode': False, 'target_url': 'http://127.0.0.1:8765/hook', 'request_timeout_ms': 1500, 'table_prefix': 'live%d' % int(time.time())}
    pass
    l1 = go({**LIVE, 'action': 'ingest', 'demo_batch': 'A'}, 'l1_live_ingest')
    lo = {e.split(' | ')[0]: e.split(' | ')[1] for e in rep(l1)['events'][:6]}
    check('L1 live HTTP: 200/429/503/400/exhausted/timeout handled', lo == {'evt-1001': 'delivered', 'evt-1002': 'delivered', 'evt-1003': 'delivered', 'evt-1004': 'dead_letter', 'evt-1005': 'failed_queue', 'evt-1006': 'unknown_outcome'}, json.dumps(lo))
    m = json.loads(urllib.request.urlopen('http://127.0.0.1:8765/').read())
    t2 = [x['at'] for x in m['log'] if x['eid'] == 'evt-1002']
    check('L2 live: real Retry-After header respected', len(t2) == 2 and t2[1] - t2[0] >= 0.95, f"gap {t2[1]-t2[0]:.2f}s")
    check('L3 live: 400 sent once, Authorization never forwarded', m['tries'].get('evt-1004') == 1 and not any(x['auth_header_sent'] for x in m['log']), f"tries {m['tries']}")
    lb = go({**LIVE, 'action': 'ingest', 'demo_batch': 'B'}, 'lb_live_ingest_B')
    e7 = [e for e in rep(lb)['events'] if e.startswith('evt-1007 |')]
    check('L5 live: dropped connection after sending -> unknown_outcome, not retried, only a safe error code stored', oc(lb, 'evt-1007') == ['unknown_outcome'] and oc(lb, 'evt-1002') == ['conflict'] and e7 and 'tries 1 ' in e7[0] and 'ECONNRESET:' in e7[0], e7[0] if e7 else '')
    l2 = go({**LIVE, 'action': 'replay'}, 'l2_live_replay')
    l3 = go({**LIVE, 'action': 'replay', 'replay_ids': ['evt-1006'], 'allow_unknown_outcome_replay': True}, 'l3_live_replay_unknown')
    m = json.loads(urllib.request.urlopen('http://127.0.0.1:8765/').read())
    check('L4 live replay: queue recovered, receiver processed each key once', oc(l2, 'evt-1005') == ['delivered'] and oc(l3, 'evt-1006') == ['delivered'] and all(v == 1 for v in m['processed'].values()) and len(m['processed']) == 5, f"processed keys {sorted(m['processed'])}")
    lr = go({**LIVE, 'action': 'reset_demo', 'confirm_reset': 'RESET-DEMO'}, 'live_reset')
    check('G1 reset is refused in live mode', lr['status'] == 'error' and 'only works in demo mode' in (err(lr) or ''), err(lr))
    ls = (out(go({**LIVE, 'action': 'status'}, 'live_status'), 'Status report') or [{}])[0]
    ds = st()
    check('G2 demo and live data are separate tables', ls.get('stored_events') == 7 and ds.get('stored_events') == LOG['parallel_status']['stored_events'], f"live {ls.get('stored_events')} events, demo {ds.get('stored_events')} (unchanged)")
finally:
    mock.terminate()
bp = go({'action': 'status', 'table_prefix': 'whh_demo'}, 'bad_prefix')
ran = list(bp['data']['resultData']['runData'].keys())
check('G4 unsafe table_prefix (whh_demo) rejected before any table is created', bp['status'] == 'error' and 'table_prefix' in (err(bp) or '') and 'Ensure events table' not in ran, f"{err(bp)} / nodes run: {ran}")
nr = go({'action': 'reset_demo'}, 'reset_no_confirm')
check('G3 reset without confirm_reset is refused', nr['status'] == 'error' and 'RESET-DEMO' in (err(nr) or ''), err(nr))
json.dump({'results': RESULTS, 'observations': OBS, 'reports': {k: rep(v) for k, v in LOG.items() if isinstance(v, dict) and 'data' in v}, 'status_after': s2, 'parallel_status': sp}, open('demo_results.json', 'w'), indent=1)
print('SUMMARY', sum(1 for r in RESULTS if r[1]), '/', len(RESULTS))
