#!/usr/bin/env python3
import json
import os
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "cost_guard.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")

# 每 1M tokens 費率 (USD)，可依實際合約調整
PRICING_PER_1M = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "claude-3-7-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-5-haiku": {"input": 0.80, "output": 4.00},
    "default": {"input": 1.00, "output": 3.00},
}

FALLBACK_MAP = {
    "gpt-4o": "gpt-4o-mini",
    "claude-3-7-sonnet": "claude-3-5-haiku",
}


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS budgets (
            project TEXT PRIMARY KEY,
            daily_limit_usd REAL NOT NULL DEFAULT 5.0,
            monthly_limit_usd REAL NOT NULL DEFAULT 100.0,
            auto_downgrade INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS usage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL NOT NULL,
            day_key TEXT NOT NULL,
            month_key TEXT NOT NULL,
            project TEXT NOT NULL,
            requested_model TEXT NOT NULL,
            effective_model TEXT NOT NULL,
            prompt_tokens INTEGER NOT NULL,
            completion_tokens INTEGER NOT NULL,
            cost_usd REAL NOT NULL,
            status TEXT NOT NULL
        );
        """
    )
    cur.execute(
        """
        INSERT OR IGNORE INTO budgets (project, daily_limit_usd, monthly_limit_usd, auto_downgrade)
        VALUES ('default', 5.0, 100.0, 1)
        """
    )
    conn.commit()
    conn.close()


def estimate_tokens_from_messages(messages: list) -> int:
    text = json.dumps(messages, ensure_ascii=False)
    return max(1, len(text) // 4)


def calc_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    rate = PRICING_PER_1M.get(model, PRICING_PER_1M["default"])
    cost = (prompt_tokens / 1_000_000) * rate["input"] + (completion_tokens / 1_000_000) * rate["output"]
    return round(cost, 8)


def get_spend_summary(project: str) -> dict:
    now = datetime.now()
    day_key = now.strftime("%Y-%m-%d")
    month_key = now.strftime("%Y-%m")
    conn = get_conn()
    day_spent = conn.execute(
        "SELECT COALESCE(SUM(cost_usd), 0) AS s FROM usage_logs WHERE project = ? AND day_key = ? AND status = 'allowed'",
        (project, day_key),
    ).fetchone()["s"]
    month_spent = conn.execute(
        "SELECT COALESCE(SUM(cost_usd), 0) AS s FROM usage_logs WHERE project = ? AND month_key = ? AND status = 'allowed'",
        (project, month_key),
    ).fetchone()["s"]
    conn.close()
    return {"day_key": day_key, "month_key": month_key, "day_spent": day_spent, "month_spent": month_spent}


def forward_upstream(payload: dict, auth_header: str) -> dict:
    """
    若設定 UPSTREAM_BASE_URL，則轉發至相容 OpenAI Chat Completions 的端點；
    未設定時回傳模擬回應，方便離線開發與測試。
    """
    upstream = os.environ.get("UPSTREAM_BASE_URL", "").rstrip("/")
    if not upstream:
        prompt_tokens = estimate_tokens_from_messages(payload.get("messages", []))
        completion_tokens = max(16, int(payload.get("max_tokens", 128)) // 2)
        return {
            "id": f"mock-{int(time.time() * 1000)}",
            "object": "chat.completion",
            "model": payload["model"],
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": f"[CostGuard Mock] 已透過 {payload['model']} 處理請求。",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        }

    url = f"{upstream}/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": auth_header or f"Bearer {os.environ.get('UPSTREAM_API_KEY', '')}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def process_chat_completion(project: str, payload: dict, auth_header: str = "") -> tuple[int, dict]:
    conn = get_conn()
    budget = conn.execute("SELECT * FROM budgets WHERE project = ?", (project,)).fetchone()
    if not budget:
        conn.execute(
            "INSERT INTO budgets (project, daily_limit_usd, monthly_limit_usd, auto_downgrade) VALUES (?, 5.0, 100.0, 1)",
            (project,),
        )
        conn.commit()
        budget = conn.execute("SELECT * FROM budgets WHERE project = ?", (project,)).fetchone()
    conn.close()

    requested_model = payload.get("model", "gpt-4o")
    effective_model = requested_model
    messages = payload.get("messages", [])
    est_prompt_tokens = estimate_tokens_from_messages(messages)
    est_completion_tokens = int(payload.get("max_tokens", 256))
    est_cost = calc_cost_usd(effective_model, est_prompt_tokens, est_completion_tokens)

    summary = get_spend_summary(project)
    downgraded = False

    # 接近當日預算 80% 且開啟自動降級時，切換至較便宜的備援模型
    if (
        budget["auto_downgrade"]
        and effective_model in FALLBACK_MAP
        and (summary["day_spent"] + est_cost) >= budget["daily_limit_usd"] * 0.8
    ):
        effective_model = FALLBACK_MAP[effective_model]
        est_cost = calc_cost_usd(effective_model, est_prompt_tokens, est_completion_tokens)
        downgraded = True

    now = time.time()
    if (summary["day_spent"] + est_cost) > budget["daily_limit_usd"] or (
        summary["month_spent"] + est_cost
    ) > budget["monthly_limit_usd"]:
        conn = get_conn()
        conn.execute(
            """
            INSERT INTO usage_logs
            (created_at, day_key, month_key, project, requested_model, effective_model,
             prompt_tokens, completion_tokens, cost_usd, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'blocked')
            """,
            (
                now,
                summary["day_key"],
                summary["month_key"],
                project,
                requested_model,
                effective_model,
                est_prompt_tokens,
                0,
                0.0,
                "blocked",
            ),
        )
        conn.commit()
        conn.close()
        return 429, {
            "error": {
                "message": f"專案 '{project}' 已達日/月預算上限，請求已阻擋。",
                "type": "budget_exceeded",
                "day_spent": round(summary["day_spent"], 6),
                "daily_limit_usd": budget["daily_limit_usd"],
                "month_spent": round(summary["month_spent"], 6),
                "monthly_limit_usd": budget["monthly_limit_usd"],
            }
        }

    forward_payload = dict(payload)
    forward_payload["model"] = effective_model

    try:
        upstream_resp = forward_upstream(forward_payload, auth_header)
    except urllib.error.HTTPError as e:
        return e.code, {"error": {"message": f"上游 API 錯誤: {e.code}"}}
    except Exception as e:
        return 502, {"error": {"message": f"轉發失敗: {e}"}}

    usage = upstream_resp.get("usage", {})
    prompt_tokens = int(usage.get("prompt_tokens", est_prompt_tokens))
    completion_tokens = int(usage.get("completion_tokens", est_completion_tokens))
    actual_cost = calc_cost_usd(effective_model, prompt_tokens, completion_tokens)

    conn = get_conn()
    conn.execute(
        """
        INSERT INTO usage_logs
        (created_at, day_key, month_key, project, requested_model, effective_model,
         prompt_tokens, completion_tokens, cost_usd, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'allowed')
        """,
        (
            now,
            summary["day_key"],
            summary["month_key"],
            project,
            requested_model,
            effective_model,
            prompt_tokens,
            completion_tokens,
            actual_cost,
        ),
    )
    conn.commit()
    conn.close()

    upstream_resp["cost_guard"] = {
        "project": project,
        "requested_model": requested_model,
        "effective_model": effective_model,
        "downgraded": downgraded,
        "cost_usd": actual_cost,
    }
    return 200, upstream_resp


class GuardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status: int, data: dict) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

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

        if path == "/api/dashboard":
            conn = get_conn()
            budgets = [dict(r) for r in conn.execute("SELECT * FROM budgets ORDER BY project").fetchall()]
            logs = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM usage_logs ORDER BY id DESC LIMIT 50"
                ).fetchall()
            ]
            totals = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN status='allowed' THEN cost_usd ELSE 0 END), 0) AS total_cost,
                    COALESCE(SUM(CASE WHEN status='allowed' THEN 1 ELSE 0 END), 0) AS allowed_count,
                    COALESCE(SUM(CASE WHEN status='blocked' THEN 1 ELSE 0 END), 0) AS blocked_count
                FROM usage_logs
                """
            ).fetchone()
            conn.close()
            self._send_json(200, {"totals": dict(totals), "budgets": budgets, "logs": logs})
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._read_json()

        if path == "/api/budgets":
            project = str(body.get("project", "default")).strip() or "default"
            daily = float(body.get("daily_limit_usd", 5.0))
            monthly = float(body.get("monthly_limit_usd", 100.0))
            auto_downgrade = 1 if body.get("auto_downgrade", True) else 0
            conn = get_conn()
            conn.execute(
                """
                INSERT INTO budgets (project, daily_limit_usd, monthly_limit_usd, auto_downgrade)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(project) DO UPDATE SET
                    daily_limit_usd = excluded.daily_limit_usd,
                    monthly_limit_usd = excluded.monthly_limit_usd,
                    auto_downgrade = excluded.auto_downgrade
                """,
                (project, daily, monthly, auto_downgrade),
            )
            conn.commit()
            conn.close()
            self._send_json(200, {"ok": True, "project": project})
            return

        if path in ("/v1/chat/completions", "/api/chat"):
            project = self.headers.get("X-Project", body.get("project", "default")).strip() or "default"
            auth = self.headers.get("Authorization", "")
            status, resp = process_chat_completion(project, body, auth)
            self._send_json(status, resp)
            return

        self._send_json(404, {"error": "Not found"})


def run(host: str = "127.0.0.1", port: int = 8787) -> None:
    init_db()
    server = ThreadingHTTPServer((host, port), GuardHandler)
    print(f"LLM Cost Guard 啟動：http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()