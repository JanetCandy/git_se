#!/usr/bin/env python3
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import scanner

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")


class AuditHandler(BaseHTTPRequestHandler):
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
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            with open(os.path.join(STATIC_DIR, "index.html"), "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/audits":
            scanner.init_db()
            conn = scanner.get_conn()
            rows = conn.execute(
                "SELECT id, created_at, target, risk_score, level, findings_count FROM audits ORDER BY id DESC LIMIT 30"
            ).fetchall()
            conn.close()
            self._send_json(200, {"audits": [dict(r) for r in rows]})
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/scan-diff":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            diff_text = str(body.get("diff", ""))
            target = str(body.get("target", "manual-paste")).strip() or "manual-paste"
            report = scanner.scan_diff_text(diff_text)
            audit_id = scanner.save_audit(target, report)
            report["audit_id"] = audit_id
            report["target"] = target
            self._send_json(200, report)
            return

        self._send_json(404, {"error": "Not found"})


def run(host: str = "127.0.0.1", port: int = 8790) -> None:
    scanner.init_db()
    server = ThreadingHTTPServer((host, port), AuditHandler)
    print(f"DiffRisk Guard Dashboard: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()