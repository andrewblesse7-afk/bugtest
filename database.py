"""Small SQLite queries. All stored timestamps are UTC ISO 8601 strings."""
from contextlib import contextmanager
import json
import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS apis (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, url TEXT NOT NULL,
    method TEXT NOT NULL CHECK(method IN ('GET','POST')),
    expected_status INTEGER NOT NULL, expect_json INTEGER NOT NULL,
    timeout REAL NOT NULL, max_response_time_ms REAL NOT NULL, request_body TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, is_active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS check_results (
    id INTEGER PRIMARY KEY, api_id INTEGER NOT NULL REFERENCES apis(id),
    checked_at TEXT NOT NULL, name TEXT NOT NULL, url TEXT NOT NULL, method TEXT NOT NULL,
    actual_status INTEGER, expected_status INTEGER NOT NULL, status_category TEXT,
    response_time_ms REAL NOT NULL, success INTEGER NOT NULL, json_validation TEXT NOT NULL,
    failure_type TEXT NOT NULL, recommendation TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS by_api_date ON check_results(api_id, checked_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS by_date ON check_results(checked_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS by_status ON check_results(actual_status);
"""


@contextmanager
def connect():
    db = sqlite3.connect(os.environ.get("API_MONITOR_DB", "monitor.db"), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connect() as db:
        db.executescript(SCHEMA)


def save_api(api, api_id=None):
    with connect() as db:
        if api_id is None:
            row = db.execute("""
                INSERT INTO apis (name,url,method,expected_status,expect_json,timeout,
                                  max_response_time_ms,request_body)
                VALUES (:name,:url,:method,:expected_status,:expect_json,:timeout,
                        :max_response_time_ms,:request_body)
            """, api)
            return row.lastrowid
        db.execute("""UPDATE apis SET name=:name, url=:url, method=:method,
            expected_status=:expected_status, expect_json=:expect_json, timeout=:timeout,
            max_response_time_ms=:max_response_time_ms, request_body=:request_body
            WHERE id=:id AND is_active=1""", dict(api, id=api_id))
        return api_id


def list_apis(search=""):
    with connect() as db:
        rows = db.execute("""SELECT * FROM apis WHERE is_active=1 AND
            (instr(lower(name), lower(?)) OR instr(lower(url), lower(?)))
            ORDER BY name, id""", (search, search))
        return [dict(row) for row in rows]


def archive_api(api_id):
    with connect() as db:
        db.execute("UPDATE apis SET is_active=0 WHERE id=?", (api_id,))


def save_results(results):
    with connect() as db:
        db.executemany("""INSERT INTO check_results
            (api_id, checked_at, name, url, method, actual_status, expected_status,
             status_category, response_time_ms, success, json_validation, failure_type, recommendation)
            VALUES (:api_id,:checked_at,:name,:url,:method,:actual_status,:expected_status,
                :status_category,:response_time_ms,:success,:json_validation,:failure_type,:recommendation)
            """, [dict(r, failure_type=json.dumps(r["failure_type"])) for r in results])
