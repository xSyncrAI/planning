"""Disposable network observer/fault fixture; never part of application runtime."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import httpx
AUDIT = Path('/tmp/xs052-network.jsonl')
CONTROL = Path('/tmp/xs052-network-fault')
class Proxy(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def forward(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        headers = {k:v for k,v in self.headers.items() if k.lower() not in ['host','connection','accept-encoding','content-length']}
        try:
            response = httpx.request(self.command, 'http://127.0.0.1:57296'+self.path, headers=headers, content=body, timeout=15)
            data = response.content
            tampered = False
            if self.path == '/api/v1/auth/csrf' and self.command == 'POST' and CONTROL.exists() and response.status_code == 200:
                CONTROL.unlink(); data=json.dumps({'csrf_token':'b'*43}).encode(); tampered=True
            self.send_response(response.status_code)
            for k,v in response.headers.multi_items():
                if k.lower() not in ['content-length','transfer-encoding','connection','content-encoding']:
                    self.send_header(k,v)
            self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
            with AUDIT.open('a') as f:
                f.write(json.dumps({'path':self.path.split('?')[0], 'method':self.command, 'trusted_origin':self.headers.get('Origin') in ['http://127.0.0.1:5191','http://127.0.0.1:5192'], 'referer_present': bool(self.headers.get('Referer')), 'status':response.status_code, 'proof_fault':tampered})+'\n')
        except (httpx.HTTPError, BrokenPipeError):
            self.send_error(503)
    do_GET=forward
    do_POST=forward
ThreadingHTTPServer(('127.0.0.1',5195),Proxy).serve_forever()
