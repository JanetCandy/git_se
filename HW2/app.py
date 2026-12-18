#!/usr/bin/env python3
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "nqu_sis.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")
SECRET_KEY = os.environ.get("NQU_SIS_SECRET", "dev-secret-change-in-prod")
SESSIONS = {}  # token -> {"student_id": ..., "exp": ...}


def hash_password(password: str) -> str:
    return hashlib.sha256(f"{SECRET_KEY}:{password}".encode("utf-8")).hexdigest()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS students (
            student_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            grade INTEGER NOT NULL,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS courses (
            code TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            instructor TEXT NOT NULL,
            credits INTEGER NOT NULL,
            capacity INTEGER NOT NULL,
            day_of_week INTEGER NOT NULL,
            periods TEXT NOT NULL,
            room TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS enrollments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL REFERENCES students(student_id),
            course_code TEXT NOT NULL REFERENCES courses(code),
            score INTEGER,
            UNIQUE(student_id, course_code)
        );
        """
    )

    students = [
        ("111410001", "王小明", "資訊工程學系", 3, hash_password("1234")),
        ("111410002", "林小華", "企業管理學系", 2, hash_password("1234")),
    ]
    for s in students:
        cur.execute(
            "INSERT OR IGNORE INTO students (student_id, name, department, grade, password_hash) VALUES (?, ?, ?, ?, ?)",
            s,
        )

    courses = [
        ("CS301", "軟體工程", "陳教授", 3, 2, 1, "2,3,4", "理工大樓 302"),
        ("CS305", "資料庫系統", "林教授", 3, 35, 1, "3,4", "理工大樓 205"),
        ("CS310", "作業系統", "張教授", 3, 30, 3, "2,3,4", "理工大樓 401"),
        ("GE201", "金門閩南文化導論", "李老師", 2, 50, 4, "5,6", "人文大樓 103"),
        ("PE102", "羽球初級", "黃老師", 1, 25, 5, "3,4", "體育館"),
    ]
    for c in courses:
        cur.execute(
            """
            INSERT OR IGNORE INTO courses
            (code, title, instructor, credits, capacity, day_of_week, periods, room)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            c,
        )

    # 預設已修/已選資料
    cur.execute(
        "INSERT OR IGNORE INTO enrollments (student_id, course_code, score) VALUES (?, ?, ?)",
        ("111410001", "GE201", 88),
    )
    cur.execute(
        "INSERT OR IGNORE INTO enrollments (student_id, course_code, score) VALUES (?, ?, ?)",
        ("111410002", "CS301", None),
    )

    conn.commit()
    conn.close()


def parse_periods(periods_str: str) -> set:
    return {int(p.strip()) for p in periods_str.split(",") if p.strip()}


def get_session(headers) -> dict | None:
    auth = headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth.split(" ", 1)[1].strip()
    sess = SESSIONS.get(token)
    if not sess or sess["exp"] < time.time():
        SESSIONS.pop(token, None)
        return None
    return sess


class SisHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            html_path = os.path.join(STATIC_DIR, "index.html")
            with open(html_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/health":
            self._send_json(200, {"status": "ok", "system": "NQU SIS Mock"})
            return

        sess = get_session(self.headers)
        if not sess:
            self._send_json(401, {"error": "未登入或登入已逾時"})
            return

        student_id = sess["student_id"]
        conn = get_conn()
        cur = conn.cursor()

        try:
            if path == "/api/me":
                row = cur.execute(
                    "SELECT student_id, name, department, grade FROM students WHERE student_id = ?",
                    (student_id,),
                ).fetchone()
                self._send_json(200, {"student": dict(row)})
                return

            if path == "/api/courses":
                qs = parse_qs(parsed.query)
                keyword = qs.get("q", [""])[0].strip().lower()
                rows = cur.execute("SELECT * FROM courses ORDER BY code").fetchall()
                enrolled_codes = {
                    r["course_code"]
                    for r in cur.execute(
                        "SELECT course_code FROM enrollments WHERE student_id = ?",
                        (student_id,),
                    ).fetchall()
                }
                result = []
                for r in rows:
                    item = dict(r)
                    count = cur.execute(
                        "SELECT COUNT(*) AS cnt FROM enrollments WHERE course_code = ?",
                        (r["code"],),
                    ).fetchone()["cnt"]
                    item["enrolled_count"] = count
                    item["is_enrolled"] = r["code"] in enrolled_codes
                    if keyword and (
                        keyword not in item["code"].lower()
                        and keyword not in item["title"].lower()
                        and keyword not in item["instructor"].lower()
                    ):
                        continue
                    result.append(item)
                self._send_json(200, {"courses": result})
                return

            if path == "/api/enrollments":
                rows = cur.execute(
                    """
                    SELECT c.*, e.score
                    FROM enrollments e
                    JOIN courses c ON c.code = e.course_code
                    WHERE e.student_id = ?
                    ORDER BY c.day_of_week, c.periods
                    """,
                    (student_id,),
                ).fetchall()
                items = [dict(r) for r in rows]
                total_credits = sum(i["credits"] for i in items)
                scored = [i["score"] for i in items if i["score"] is not None]
                avg_score = round(sum(scored) / len(scored), 2) if scored else None
                self._send_json(
                    200,
                    {
                        "enrollments": items,
                        "total_credits": total_credits,
                        "average_score": avg_score,
                    },
                )
                return

            self._send_json(404, {"error": "找不到資源"})
        finally:
            conn.close()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/login":
            body = self._read_json()
            student_id = str(body.get("student_id", "")).strip()
            password = str(body.get("password", ""))

            conn = get_conn()
            row = conn.execute(
                "SELECT student_id, name, department, grade, password_hash FROM students WHERE student_id = ?",
                (student_id,),
            ).fetchone()
            conn.close()

            if not row or not hmac.compare_digest(row["password_hash"], hash_password(password)):
                self._send_json(401, {"error": "學號或密碼錯誤"})
                return

            token = secrets.token_hex(24)
            SESSIONS[token] = {"student_id": student_id, "exp": time.time() + 3600 * 8}
            self._send_json(
                200,
                {
                    "token": token,
                    "student": {
                        "student_id": row["student_id"],
                        "name": row["name"],
                        "department": row["department"],
                        "grade": row["grade"],
                    },
                },
            )
            return

        sess = get_session(self.headers)
        if not sess:
            self._send_json(401, {"error": "未登入或登入已逾時"})
            return

        student_id = sess["student_id"]
        body = self._read_json()
        conn = get_conn()
        cur = conn.cursor()

        try:
            if path == "/api/enroll":
                code = str(body.get("course_code", "")).strip().upper()
                target = cur.execute("SELECT * FROM courses WHERE code = ?", (code,)).fetchone()
                if not target:
                    self._send_json(404, {"error": "查無此課程"})
                    return

                exists = cur.execute(
                    "SELECT 1 FROM enrollments WHERE student_id = ? AND course_code = ?",
                    (student_id, code),
                ).fetchone()
                if exists:
                    self._send_json(409, {"error": "已選修此課程"})
                    return

                enrolled_count = cur.execute(
                    "SELECT COUNT(*) AS cnt FROM enrollments WHERE course_code = ?",
                    (code,),
                ).fetchone()["cnt"]
                if enrolled_count >= target["capacity"]:
                    self._send_json(409, {"error": "課程人數已滿"})
                    return

                # 衝堂檢查
                target_periods = parse_periods(target["periods"])
                current_courses = cur.execute(
                    """
                    SELECT c.code, c.title, c.day_of_week, c.periods
                    FROM enrollments e
                    JOIN courses c ON c.code = e.course_code
                    WHERE e.student_id = ?
                    """,
                    (student_id,),
                ).fetchall()
                for c in current_courses:
                    if c["day_of_week"] == target["day_of_week"]:
                        if target_periods & parse_periods(c["periods"]):
                            self._send_json(
                                409,
                                {"error": f"衝堂：與「{c['code']} {c['title']}」時段重疊"},
                            )
                            return

                cur.execute(
                    "INSERT INTO enrollments (student_id, course_code, score) VALUES (?, ?, NULL)",
                    (student_id, code),
                )
                conn.commit()
                self._send_json(200, {"message": f"加選成功：{code} {target['title']}"})
                return

            if path == "/api/drop":
                code = str(body.get("course_code", "")).strip().upper()
                cur.execute(
                    "DELETE FROM enrollments WHERE student_id = ? AND course_code = ?",
                    (student_id, code),
                )
                conn.commit()
                if cur.rowcount == 0:
                    self._send_json(404, {"error": "尚未選修此課程"})
                    return
                self._send_json(200, {"message": f"退選成功：{code}"})
                return

            self._send_json(404, {"error": "找不到資源"})
        finally:
            conn.close()


def run_server(host: str = "127.0.0.1", port: int = 8080) -> None:
    init_db()
    server = ThreadingHTTPServer((host, port), SisHandler)
    print(f"NQU SIS 模擬系統已啟動：http://{host}:{port}")
    print("測試帳號：111410001 / 1234 或 111410002 / 1234")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n伺服器已關閉")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()