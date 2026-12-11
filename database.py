import json
import os
import sqlite3
from contextlib import contextmanager


@contextmanager
def connection():
    db = sqlite3.connect(os.getenv("API_MONITOR_DB", "monitor.db"), timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS apis(
            id INTEGER PRIMARY KEY, name TEXT, url TEXT, method TEXT,
            expected_status INTEGER, expect_json INTEGER, timeout REAL,
            max_response_time_ms REAL, request_body TEXT, is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS results(
            id INTEGER PRIMARY KEY, api_id INTEGER REFERENCES apis(id), name TEXT,
            url TEXT, method TEXT, checked_at TEXT, actual_status INTEGER,
            expected_status INTEGER, response_time_ms REAL, success INTEGER,
            failure_types TEXT, recommendation TEXT, json_validation TEXT, is_demo INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS results_date ON results(checked_at);
        CREATE INDEX IF NOT EXISTS results_api ON results(api_id,checked_at);
        CREATE INDEX IF NOT EXISTS results_status ON results(actual_status);
        """)

        columns = {r["name"] for r in db.execute("PRAGMA table_info(apis)")}
        if "created_at" not in columns:
            db.execute("ALTER TABLE apis ADD COLUMN created_at TEXT")


def save_api(api, api_id=None):
    data = dict(api, request_body=json.dumps(api.get("request_body")))
    with connection() as db:
        if api_id is None:
            return db.execute("""INSERT INTO apis
                (name,url,method,expected_status,expect_json,timeout,max_response_time_ms,request_body)
                VALUES (:name,:url,:method,:expected_status,:expect_json,:timeout,:max_response_time_ms,:request_body)
                """, data).lastrowid
        db.execute("""UPDATE apis SET name=:name,url=:url,method=:method,
            expected_status=:expected_status,expect_json=:expect_json,timeout=:timeout,
            max_response_time_ms=:max_response_time_ms,request_body=:request_body WHERE id=:id""",
            dict(data, id=api_id))
        return api_id


def apis(search=""):
    with connection() as db:
        rows = db.execute("""SELECT * FROM apis WHERE is_active=1
            AND (instr(lower(name),lower(?)) OR instr(lower(url),lower(?))) ORDER BY id""", (search,search))
        return [dict(row, request_body=json.loads(row["request_body"])) for row in rows]


def archive(api_id):
    with connection() as db:
        db.execute("UPDATE apis SET is_active=0 WHERE id=?", (api_id,))


def insert_results(db, rows, demo=False):
    for row in rows:
        db.execute("""INSERT INTO results(api_id,name,url,method,checked_at,actual_status,
            expected_status,response_time_ms,success,failure_types,recommendation,json_validation,is_demo)
            VALUES (:api_id,:name,:url,:method,:checked_at,:actual_status,:expected_status,
            :response_time_ms,:success,:failure_types,:recommendation,:json_validation,:is_demo)""",
            dict(row, failure_types=json.dumps(row["failure_types"]), is_demo=demo))


def save_results(rows):
    with connection() as db:
        insert_results(db, rows)


def where(filters):
    clauses, args = ["1"], []
    for key, op in (("start", ">="), ("end", "<")):
        if filters.get(key):
            clauses.append("checked_at " + op + " ?")
            args.append(filters[key])
    if filters.get("search"):
        clauses.append("(instr(lower(name),lower(?)) OR instr(lower(url),lower(?)))")
        args.extend([filters["search"]]*2)
    status = filters.get("status", "All")
    if status == "No HTTP Response":
        clauses.append("actual_status IS NULL")
    elif str(status).endswith("xx"):
        clauses.append("actual_status BETWEEN ? AND ?")
        args.extend([int(status[0])*100,int(status[0])*100+99])
    elif status != "All":
        clauses.append("actual_status=?")
        args.append(int(status))
    if filters.get("failure", "All") != "All":
        clauses.append("EXISTS(SELECT 1 FROM json_each(failure_types) WHERE value=?)")
        args.append(filters["failure"])
    if filters.get("over") is not None:
        clauses.append("response_time_ms>?")
        args.append(filters["over"])
    if filters.get("source", "All") != "All":
        clauses.append("is_demo=?")
        args.append(filters["source"] == "Demo Data")
    return " WHERE " + " AND ".join(clauses), args


def history(filters, page=None, oldest=False):
    clause, args = where(filters)
    order = "ASC" if oldest else "DESC"
    query = "SELECT * FROM results" + clause + f" ORDER BY checked_at {order},id {order}"
    if page is not None:
        query += " LIMIT 20 OFFSET ?"
        args.append((page-1)*20)
    with connection() as db:
        return [dict(r) for r in db.execute(query,args)]


def count(filters):
    clause,args = where(filters)
    with connection() as db:
        return db.execute("SELECT count(*) FROM results"+clause,args).fetchone()[0]


def trend(filters):
    clause,args = where(filters)
    with connection() as db:
        return [dict(r) for r in db.execute("""SELECT substr(checked_at,1,10) AS date,
            avg(response_time_ms) AS milliseconds FROM results""" + clause +
            " AND actual_status IS NOT NULL GROUP BY date ORDER BY date",args)]


def clear_demo():
    with connection() as db:
        db.execute("DELETE FROM results WHERE is_demo=1")
