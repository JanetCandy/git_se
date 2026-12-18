import json
import os
import urllib.error
import urllib.request

BASE_URL = os.environ.get("APP_URL", "http://127.0.0.1:3000")


def request_json(method: str, path: str, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(f"{BASE_URL}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        return e.code, json.loads(raw) if raw else None


def test_health_and_crud_flow():
    status, data = request_json("GET", "/api/health")
    assert status == 200
    assert data == {"status": "ok"}

    # 建立待辦
    status, created = request_json("POST", "/api/todos", {"title": "API 系統測試"})
    assert status == 201
    todo_id = created["id"]
    assert created["title"] == "API 系統測試"

    # 空白標題應回 400
    status, _ = request_json("POST", "/api/todos", {"title": "   "})
    assert status == 400

    # 查詢清單
    status, items = request_json("GET", "/api/todos")
    assert status == 200
    assert any(item["id"] == todo_id for item in items)

    # 刪除待辦
    status, _ = request_json("DELETE", f"/api/todos/{todo_id}")
    assert status == 204

    # 再次刪除應回 404
    status, _ = request_json("DELETE", f"/api/todos/{todo_id}")
    assert status == 404