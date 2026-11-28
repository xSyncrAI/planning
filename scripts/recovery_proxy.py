"""063 disposable forwarding proxy. No credential or body logging."""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address):
        super().__init__(address, Handler)
        self.lock = threading.Lock()
        self.armed = None
        self.dropped = 0


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.forward()

    def do_POST(self):
        self.forward()

    def forward(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.path == "/_recovery":
            with self.server.lock:
                if self.command == "POST":
                    self.server.armed = json.loads(body)["path"]
                data = json.dumps(
                    {"armed": self.server.armed, "dropped": self.server.dropped}
                ).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(data)
            return
        target = (
            "http://workflow:8001"
            if self.path.startswith("/internal/")
            else "http://api:8000"
        )
        headers = {
            k: v
            for k, v in self.headers.items()
            if k.lower() not in {"host", "connection", "content-length"}
        }
        try:
            with httpx.Client(trust_env=False, timeout=30) as client:
                response = client.request(
                    self.command, target + self.path, headers=headers, content=body
                )
            with self.server.lock:
                drop = (
                    self.command == "POST"
                    and self.path == self.server.armed
                    and response.is_success
                )
                if drop:
                    self.server.armed = None
                    self.server.dropped += 1
            if drop:
                self.close_connection = True
                self.connection.shutdown(socket.SHUT_RDWR)
                self.connection.close()
                return
            self.send_response(response.status_code)
            for key, value in response.headers.multi_items():
                if key.lower() not in {
                    "transfer-encoding",
                    "connection",
                    "content-length",
                    "content-encoding",
                }:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(response.content)))
            self.end_headers()
            self.wfile.write(response.content)
        except (httpx.HTTPError, OSError):
            self.close_connection = True


if __name__ == "__main__":
    Server(("0.0.0.0", 8090)).serve_forever()
