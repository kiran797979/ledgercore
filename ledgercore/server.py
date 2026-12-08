"""Loopback-only simulated wallet API."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .ledger import Ledger


def make_handler(ledger: Ledger):
    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, value):
            body = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlparse(self.path).path
            try:
                if path == "/health":
                    self.send_json(200, {"ok": True})
                elif path == "/reconcile":
                    self.send_json(200, ledger.reconcile())
                elif path.startswith("/accounts/"):
                    self.send_json(200, ledger.account(path[len("/accounts/"):]))
                elif path.startswith("/transfers/"):
                    self.send_json(200, ledger.transfer_by_id(path[len("/transfers/"):]))
                else:
                    self.send_json(404, {"error": "not found"})
            except KeyError:
                self.send_json(404, {"error": "not found"})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})

        def do_POST(self):
            path = urlparse(self.path).path
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 1 <= length <= 8192:
                    raise ValueError("request body must be 1-8192 bytes")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError("JSON object required")
                if path == "/accounts":
                    self.send_json(201, ledger.create_wallet(data.get("id")))
                elif path == "/transfers":
                    self.send_json(201, ledger.transfer(data.get("source"), data.get("destination"),
                                                         data.get("amount_cents"), data.get("idempotency_key")))
                else:
                    self.send_json(404, {"error": "not found"})
            except KeyError:
                self.send_json(404, {"error": "account not found"})
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.send_json(400, {"error": str(exc)})

        def log_message(self, *args):
            return

    return Handler


def serve(ledger: Ledger, port: int = 8800):
    if not 1 <= port <= 65535:
        raise ValueError("port must be 1-65535")
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(ledger))
    try:
        server.serve_forever()
    finally:
        server.server_close()
