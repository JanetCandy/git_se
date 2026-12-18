import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import guard


class TestCostGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.orig_db = guard.DB_PATH
        guard.DB_PATH = os.path.join(cls.tmp.name, "test_guard.db")
        guard.init_db()

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), guard.GuardHandler)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        guard.DB_PATH = cls.orig_db
        cls.tmp.cleanup()

    def post_json(self, path, payload, headers=None):
        hdrs = {"Content-Type": "application/json"}
        if headers:
            hdrs.update(headers)
        req = Request(self.base + path, data=json.dumps(payload).encode("utf-8"), headers=hdrs, method="POST")
        try:
            with urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_downgrade_and_budget_block(self):
        # 設定極小預算：0.0005 USD，讓第一筆觸發 80% 自動降級，第二筆被 429 阻擋
        status, _ = self.post_json(
            "/api/budgets",
            {"project": "opencode-demo", "daily_limit_usd": 0.0005, "monthly_limit_usd": 0.01, "auto_downgrade": 1},
        )
        self.assertEqual(status, 200)

        status, resp = self.post_json(
            "/v1/chat/completions",
            {"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}], "max_tokens": 200},
            headers={"X-Project": "opencode-demo"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(resp["cost_guard"]["effective_model"], "gpt-4o-mini")
        self.assertTrue(resp["cost_guard"]["downgraded"])

        status, err = self.post_json(
            "/v1/chat/completions",
            {"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}], "max_tokens": 500},
            headers={"X-Project": "opencode-demo"},
        )
        self.assertEqual(status, 429)
        self.assertEqual(err["error"]["type"], "budget_exceeded")


if __name__ == "__main__":
    unittest.main()