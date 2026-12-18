import os
from typing import Optional
import httpx
import psycopg2
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

DATABASE_URL = os.environ["DATABASE_URL"]
NODE_SERVICE_URL = os.environ["NODE_SERVICE_URL"]
RUST_SERVICE_URL = os.environ["RUST_SERVICE_URL"]

app = FastAPI(title="Python Microservice API")


class NoteIn(BaseModel):
    title: str
    content: str


def get_db():
    conn = psycopg2.connect(DATABASE_URL)
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id SERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    return conn


@app.get("/health")
def health():
    try:
        conn = get_db()
        conn.close()
        db_status = "ok"
    except Exception as exc:
        db_status = f"error: {exc}"
    return {"service": "api-python", "db": db_status}


@app.get("/notes")
def list_notes():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title, content, created_at FROM notes ORDER BY id DESC")
            rows = cur.fetchall()
            return [
                {"id": r[0], "title": r[1], "content": r[2], "created_at": str(r[3])}
                for r in rows
            ]
    finally:
        conn.close()


@app.post("/notes")
def create_note(item: NoteIn):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO notes (title, content) VALUES (%s, %s) RETURNING id, title, content, created_at",
                (item.title, item.content),
            )
            row = cur.fetchone()
            conn.commit()
            return {"id": row[0], "title": row[1], "content": row[2], "created_at": str(row[3])}
    finally:
        conn.close()


@app.get("/aggregate")
async def aggregate(n: Optional[int] = 1000):
    n = max(1, min(n or 1000, 100000))
    async with httpx.AsyncClient(timeout=10.0) as client:
        node_resp = await client.get(f"{NODE_SERVICE_URL}/info")
        rust_resp = await client.get(f"{RUST_SERVICE_URL}/compute", params={"n": n})

    if node_resp.status_code != 200 or rust_resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Upstream microservice error")

    return {
        "python": "ok",
        "node": node_resp.json(),
        "rust": rust_resp.json(),
    }