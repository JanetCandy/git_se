import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app as sis_app


class TestNquSis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.orig_db = sis_app.DB_PATH
        sis_app.DB_PATH = os.path.join(cls.tmp.name, "test_nqu_sis.db")
        sis_app.init_db()

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), sis_app.SisHandler)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        sis_app.DB_PATH = cls.orig_db
        cls.tmp.cleanup()

    def req(self, path, method="GET", body=None, token=None):
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        r = Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urlopen(r) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_login_enroll_conflict_and_drop(self):
        status, login_data = self.req("/api/login", "POST", {"student_id": "111410001", "password": "1234"})
        self.assertEqual(status, 200)
        token = login_data["token"]

        # 正常加選 CS301
        status, _ = self.req("/api/enroll", "POST", {"course_code": "CS301"}, token)
        self.assertEqual(status, 200)

        # 衝堂測試：CS305 與 CS301 同為週一且節次重疊
        status, err = self.req("/api/enroll", "POST", {"course_code": "CS305"}, token)
        self.assertEqual(status, 409)
        self.assertIn("衝堂", err["error"])

        # 退選 CS301
        status, _ = self.req("/api/drop", "POST", {"course_code": "CS301"}, token)
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()