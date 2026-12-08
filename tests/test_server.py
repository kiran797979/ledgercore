import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ledgercore.ledger import Ledger
from ledgercore.server import make_handler


class APITests(unittest.TestCase):
    def test_wallet_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Ledger(Path(tmp) / "ledger.db")))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            def post(path, data):
                return urlopen(Request(base + path, data=json.dumps(data).encode(),
                                       headers={"Content-Type": "application/json"}))
            try:
                with post("/accounts", {"id": "alice"}) as response:
                    self.assertEqual(response.status, 201)
                with post("/transfers", {"source": "treasury", "destination": "alice",
                                         "amount_cents": 500, "idempotency_key": "fund"}) as response:
                    self.assertEqual(response.status, 201)
                with urlopen(base + "/accounts/alice") as response:
                    self.assertEqual(json.load(response)["balance_cents"], 500)
                with urlopen(base + "/reconcile") as response:
                    self.assertTrue(json.load(response)["ok"])
                with self.assertRaises(HTTPError) as error:
                    post("/transfers", {"source": "alice", "destination": "treasury",
                                        "amount_cents": 600, "idempotency_key": "over"})
                self.assertEqual(error.exception.code, 400)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()


if __name__ == "__main__":
    unittest.main()
