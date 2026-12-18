#!/usr/bin/env python3
import html
import json
import os
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

LOCK = threading.Lock()
ROOMS = defaultdict(lambda: deque(maxlen=200))
SEQ = 0


def append_message(room: str, sender: str, text: str) -> dict:
    global SEQ
    clean_room = (room or "lobby").strip()[:32] or "lobby"
    clean_sender = (sender or "guest").strip()[:24] or "guest"
    clean_text = text.strip()[:1000]
    if not clean_text:
        raise ValueError("訊息內容不可為空")

    with LOCK:
        SEQ += 1
        msg = {
            "id": SEQ,
            "room": clean_room,
            "sender": clean_sender,
            "text": clean_text,
            "ts": time.strftime("%H:%M:%S"),
        }
        ROOMS[clean_room].append(msg)
        return msg


def get_messages(room: str, after_id: int = 0) -> list:
    clean_room = (room or "lobby").strip()[:32] or "lobby"
    with LOCK:
        return [m for m in ROOMS[clean_room] if m["id"] > after_id]


class ChatHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            index_path = os.path.join(STATIC_DIR, "index.html")
            with open(index_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/messages":
            qs = parse_qs(parsed.query)
            room = qs.get("room", ["lobby"])[0]
            try:
                after_id = int(qs.get("after", ["0"])[0])
            except ValueError:
                after_id = 0
            msgs = get_messages(room, after_id=after_id)
            self._send_json(200, {"room": room, "messages": msgs})
            return

        if path == "/api/stream":
            qs = parse_qs(parsed.query)
            room = qs.get("room", ["lobby"])[0]
            try:
                last_id = int(qs.get("after", ["0"])[0])
            except ValueError:
                last_id = 0

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()

            deadline = time.time() + 25
            try:
                while time.time() < deadline:
                    msgs = get_messages(room, after_id=last_id)
                    for m in msgs:
                        last_id = m["id"]
                        payload = json.dumps(m, ensure_ascii=False)
                        self.wfile.write(f"id: {m['id']}\ndata: {payload}\n\n".encode("utf-8"))
                    if msgs:
                        self.wfile.flush()
                    else:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/messages":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                body = json.loads(raw)
                msg = append_message(
                    room=str(body.get("room", "lobby")),
                    sender=str(body.get("sender", "guest")),
                    text=str(body.get("text", "")),
                )
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Invalid JSON"})
                return

            self._send_json(201, {"message": msg})
            return

        self._send_json(404, {"error": "Not found"})


def run(host: str = "127.0.0.1", port: int = 8795) -> None:
    server = ThreadingHTTPServer((host, port), ChatHandler)
    print(f"Realtime Chat running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()