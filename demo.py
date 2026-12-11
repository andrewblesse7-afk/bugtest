from datetime import datetime, timedelta, timezone
import random

import database
from analyzer import analyze_response
from recommendations import suggestions

PATHS = ["success", "server-error", "not-found", "unauthorized",
         "slow", "timeout", "invalid-json", "unavailable"]


def load_apis():
    with database.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        for path in PATHS:
            url = "http://127.0.0.1:8765/" + path
            existing = db.execute("SELECT id FROM apis WHERE url=? AND method='GET'",(url,)).fetchone()
            if existing:
                db.execute("UPDATE apis SET is_active=1 WHERE id=?", (existing["id"],))
            else:
                db.execute("""INSERT INTO apis(name,url,method,expected_status,expect_json,
                    timeout,max_response_time_ms,request_body)
                    VALUES (?,?,'GET',200,1,?,?,'null')""",
                    ("Demo /"+path,url,.15 if path=="timeout" else 5,150 if path=="slow" else 2000))


def generate_history():
    load_apis()
    endpoints = [a for a in database.apis() if a["url"].startswith("http://127.0.0.1:8765/")]
    now = datetime.now(timezone.utc)
    rows = []
    rng = random.Random(42)
    for index in range(10000):
        api = rng.choice(endpoints)
        status = rng.choice([200,201,302,400,401,404,429,500,502,503,None])
        elapsed = rng.randint(10,7000)
        if status is None:
            problems = [rng.choice(["Timeout","Connection Error"])]
            validation = "Not checked"
        else:
            body = "{" if rng.random()<.1 else "{}"
            problems = analyze_response(status,200,body,True,elapsed,2000)
            validation = "Invalid" if "Malformed JSON" in problems else "Valid"
        rows.append(dict(api_id=api["id"],name=api["name"],url=api["url"],method="GET",
            checked_at=(now-timedelta(days=365*index/10000)).isoformat(),actual_status=status,
            expected_status=200,response_time_ms=elapsed,success=not problems,failure_types=problems,
            recommendation=suggestions(problems,status),json_validation=validation))
    with database.connection() as db:
        db.execute("DELETE FROM results WHERE is_demo=1")
        database.insert_results(db,rows,demo=True)
