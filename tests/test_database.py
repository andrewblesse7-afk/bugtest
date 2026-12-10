import json

import database
from error_analyzer import analyze


def test_edit_and_archive_preserve_snapshot(storage):
    result = analyze(500, b"bad", 10, storage)
    result.update(api_id=storage["id"], checked_at="2026-01-01T10:00:00+00:00",
                  name=storage["name"], url=storage["url"], method=storage["method"])
    database.save_results([result])
    database.save_api(dict(storage, name="New"), storage["id"])
    assert database.list_apis("new")[0]["name"] == "New"
    database.archive_api(storage["id"])
    assert database.list_apis() == []
    with database.connect() as db:
        row = db.execute("SELECT * FROM check_results").fetchone()
        assert row["name"] == "Sample"
        assert json.loads(row["failure_type"]) == result["failure_type"]


def test_dashboard_uses_latest_check(storage):
    result = analyze(200, b"{}", 10, storage)
    result.update(api_id=storage["id"], checked_at="2026-03-01T10:00:00+00:00",
                  name="Sample", url=storage["url"], method="GET")
    database.save_results([result, dict(result, success=False, response_time_ms=30)])
    endpoints, latest, trend = database.dashboard_data()
    assert len(endpoints) == 1 and endpoints[0]["success"] == 0
    assert len(latest) == 2 and trend[0]["ms"] == 20
