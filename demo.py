"""Presets for the routes on the project's local FastAPI server."""
from datetime import datetime, timedelta, timezone
import random

import database
from error_analyzer import analyze

BASE_URL = "http://127.0.0.1:8765"
PATHS = ("success", "server-error", "not-found", "unauthorized",
         "slow", "timeout", "invalid-json", "unavailable")


def demo_endpoints(db, activate=True):
    endpoints = []
    routes = [("GET", path) for path in PATHS] + [("POST", "success")]
    for method, path in routes:
        url = f"{BASE_URL}/{path}"
        row = db.execute("""SELECT id FROM apis WHERE method=? AND url=?
                            ORDER BY is_active DESC, id LIMIT 1""", (method, url)).fetchone()
        if row:
            api_id = row["id"]
            if activate:
                db.execute("UPDATE apis SET is_active=1 WHERE id=?", (api_id,))
        else:
            api_id = db.execute("""INSERT INTO apis
                (name,url,method,expected_status,expect_json,timeout,max_response_time_ms,is_active)
                VALUES (?,?,?,200,1,?,?,?)""",
                (f"Demo {method} /{path}", url, method, 0.2 if path == "timeout" else 10,
                 150 if path == "slow" else 2000, activate)).lastrowid
        endpoints.append(dict(db.execute("SELECT * FROM apis WHERE id=?", (api_id,)).fetchone()))
    return endpoints


def load_demo_apis():
    with database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        return demo_endpoints(db)


def synthetic_rows(endpoints):
    now = datetime.now(timezone.utc)
    rng = random.Random()
    statuses = {"server-error": 500, "not-found": 404, "unauthorized": 401, "unavailable": 503}
    for index in range(10000):
        api = rng.choice(endpoints)
        path = api["url"].rsplit("/", 1)[1]
        status = statuses.get(path, 200)
        elapsed = rng.randint(8, 180)
        error = None
        if path == "timeout":
            status, elapsed, error = None, 200, "Timeout"
        elif rng.random() < 0.04:
            status, error = None, "Connection Error"
        elif path == "slow" or rng.random() < 0.1:
            elapsed = rng.randint(250, 7500)
        content = b"{" if path == "invalid-json" else b"{}"
        result = analyze(status, content, elapsed, api, error)
        stamp = now - timedelta(days=365 * index / 10000)
        result.update(api_id=api["id"], name=api["name"], url=api["url"],
                      method=api["method"], checked_at=stamp.isoformat(timespec="microseconds"))
        yield result


def generate_demo_history():
    with database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        endpoints = demo_endpoints(db, activate=False)
        db.execute("DELETE FROM check_results WHERE is_demo=1")
        database.insert_results(db, synthetic_rows(endpoints), is_demo=True)


def clear_demo_history():
    with database.connect() as db:
        return db.execute("DELETE FROM check_results WHERE is_demo=1").rowcount
