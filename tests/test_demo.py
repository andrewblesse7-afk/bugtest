import database
from demo import load_demo_apis
from test_api import app


def test_load_is_repeatable_and_covers_local_routes(storage):
    endpoints = load_demo_apis()
    routes = {(m, r.path) for r in app.routes if r.path not in
              ("/docs", "/openapi.json", "/redoc", "/docs/oauth2-redirect") for m in r.methods}
    assert {(a["method"], a["url"].split("8765")[1]) for a in endpoints} == routes
    database.archive_api(endpoints[0]["id"])
    assert load_demo_apis() == endpoints
    assert len(database.list_apis()) == len(routes) + 1


def test_generate_replace_and_clear_keep_real_check(storage):
    from demo import clear_demo_history, generate_demo_history
    from error_analyzer import analyze

    real = analyze(200, b"{}", 10, storage)
    real.update(api_id=storage["id"], checked_at="2025-01-01", name="Real",
                url=storage["url"], method="GET")
    database.save_results([real])
    for _ in range(2):
        generate_demo_history()
        with database.connect() as db:
            row = db.execute("""SELECT count(*), count(distinct api_id), count(distinct failure_type),
                count(distinct substr(checked_at,1,10)) FROM check_results WHERE is_demo=1""").fetchone()
            assert tuple(row)[:2] == (10000, 9)
            assert row[2] >= 7 and row[3] >= 365
    assert len(database.list_apis()) == 1
    load_demo_apis()
    assert len(database.dashboard_data()[1]) == 1
    assert clear_demo_history() == 10000
    with database.connect() as db:
        assert [tuple(r) for r in db.execute("SELECT name,is_demo FROM check_results")] == [("Real", 0)]


def test_demo_report_filters_and_export(storage):
    import io
    import pandas as pd
    import reports
    from demo import generate_demo_history

    generate_demo_history()
    assert reports.count_results({"source": "Real Data"}) == 0
    filters = dict(source="Demo Data", search="/unavailable", status="5xx", failure="Server Error")
    count = reports.count_results(filters)
    assert count > 200
    assert len(reports.fetch_results(filters, page=2)) == 20
    assert reports.trend_data(filters, count)
    csv = pd.read_csv(io.BytesIO(reports.export_csv(filters)))
    assert len(csv) == count
    assert set(csv["Data Source"]) == {"Demo Data"}
    assert set(csv["HTTP Status"]) == {503}
