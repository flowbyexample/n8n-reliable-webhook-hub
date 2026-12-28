# Local test receiver (not part of the template): real HTTP status codes and headers.
import json, sys, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
tries, processed, log = {}, {}, []
lock = threading.Lock()
PLAN = {'evt-1002': '429', 'evt-1003': '503x2', 'evt-1004': '400', 'evt-1005': '503x4', 'evt-1006': 'slow_commit', 'evt-1007': 'drop'}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body=None, headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items(): self.send_header(k, v)
        b = json.dumps(body or {}).encode(); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers()
        try: self.wfile.write(b)
        except Exception: pass
    def do_GET(self):
        with lock: self.send(200, {'tries': tries, 'processed': processed, 'log': log})
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0); body = self.rfile.read(n)
        eid = self.headers.get('X-Event-Id', '?'); key = self.headers.get('Idempotency-Key')
        with lock:
            tries[eid] = tries.get(eid, 0) + 1; t = tries[eid]
            log.append({'eid': eid, 'try': t, 'key': key, 'auth_header_sent': 'Authorization' in self.headers, 'at': time.time()})
        plan = PLAN.get(eid, 'ok')
        def commit():
            with lock:
                if key in processed: return self.send(200, {'already_processed': True})
                processed[key] = 1
            return self.send(200, {'processed': True})
        if plan == 'drop':  # close the connection without any response (after receiving the request)
            self.close_connection = True; self.connection.shutdown(2); return
        if plan == '429' and t == 1: return self.send(429, {}, {'Retry-After': '1'})
        if plan == '503x2' and t <= 2: return self.send(503)
        if plan == '400': return self.send(400, {'error': 'customer_id is required'})
        if plan == '503x4' and t <= 4: return self.send(503)
        if plan == 'slow_commit' and t == 1:
            with lock: processed[key] = 1
            time.sleep(3); return self.send(200, {'processed': True})
        return commit()
ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1]) if len(sys.argv) > 1 else 8765), H).serve_forever()
