"""Presets for the routes on the project's local FastAPI server."""
import database

BASE_URL = "http://127.0.0.1:8765"
PATHS = ("success", "server-error", "not-found", "unauthorized",
         "slow", "timeout", "invalid-json", "unavailable")


def demo_endpoints(db):
    endpoints = []
    routes = [("GET", path) for path in PATHS] + [("POST", "success")]
    for method, path in routes:
        url = f"{BASE_URL}/{path}"
        row = db.execute("""SELECT id FROM apis WHERE method=? AND url=?
                            ORDER BY is_active DESC, id LIMIT 1""", (method, url)).fetchone()
        if row:
            api_id = row["id"]
            db.execute("UPDATE apis SET is_active=1 WHERE id=?", (api_id,))
        else:
            api_id = db.execute("""INSERT INTO apis
                (name,url,method,expected_status,expect_json,timeout,max_response_time_ms)
                VALUES (?,?,?,200,1,?,?)""",
                (f"Demo {method} /{path}", url, method, 0.2 if path == "timeout" else 10,
                 150 if path == "slow" else 2000)).lastrowid
        endpoints.append(dict(db.execute("SELECT * FROM apis WHERE id=?", (api_id,)).fetchone()))
    return endpoints


def load_demo_apis():
    with database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        return demo_endpoints(db)
