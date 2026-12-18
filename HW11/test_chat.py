import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server


class TestRealtimeChat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.ChatHandler)
        cls.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_post_and_list_messages(self):
        payload = json.dumps({"room": "cs-room", "sender": "alice", "text": "hello"}).encode("utf-8")
        req = Request(f"{self.base}/api/messages", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req) as resp:
            self.assertEqual(resp.status, 201)
            created = json.loads(resp.read().decode("utf-8"))["message"]
            self.assertEqual(created["text"], "hello")

        with urlopen(f"{self.base}/api/messages?room=cs-room&after=0") as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(any(m["text"] == "hello" for m in data["messages"]))

    def test_reject_empty_message(self):
        payload = json.dumps({"room": "cs-room", "sender": "alice", "text": "   "}).encode("utf-8")
        req = Request(f"{self.base}/api/messages", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with self.assertRaises(HTTPError) as ctx:
            urlopen(req)
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main()