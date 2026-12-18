import io
import json
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer

import mycurl


class MockHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # 靜音測試伺服器日誌

    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/hello")
            self.end_headers()
            return
        if self.path == "/auth":
            auth = self.headers.get("Authorization", "")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(auth.encode("utf-8"))
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("X-Test", "ok")
        self.end_headers()
        self.wfile.write(b"Hello from mock server")

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("X-Head", "true")
        self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        resp = {
            "body": body,
            "content_type": self.headers.get("Content-Type"),
            "custom": self.headers.get("X-Custom"),
        }
        self.wfile.write(json.dumps(resp).encode("utf-8"))


class TestMyCurl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), MockHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def run_cli(self, args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = mycurl.main(args)
        return code, buf.getvalue()

    def test_get(self):
        code, out = self.run_cli([f"{self.base_url}/hello"])
        self.assertEqual(code, 0)
        self.assertIn("Hello from mock server", out)

    def test_head(self):
        code, out = self.run_cli(["-I", f"{self.base_url}/hello"])
        self.assertEqual(code, 0)
        self.assertIn("HTTP/1.1 200 OK", out)
        self.assertIn("X-Head: true", out)

    def test_post_json(self):
        code, out = self.run_cli([
            "-X", "POST",
            "-H", "Content-Type: application/json",
            "-H", "X-Custom: 123",
            "-d", '{"name":"test"}',
            f"{self.base_url}/echo",
        ])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["body"], '{"name":"test"}')
        self.assertEqual(data["content_type"], "application/json")
        self.assertEqual(data["custom"], "123")

    def test_redirect_follow(self):
        code, out = self.run_cli(["-L", f"{self.base_url}/redirect"])
        self.assertEqual(code, 0)
        self.assertIn("Hello from mock server", out)

    def test_basic_auth(self):
        code, out = self.run_cli(["-u", "admin:secret", f"{self.base_url}/auth"])
        self.assertEqual(code, 0)
        self.assertIn("Basic YWRtaW46c2VjcmV0", out)


if __name__ == "__main__":
    unittest.main()