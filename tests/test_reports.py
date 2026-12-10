import io

import pandas as pd

import database
from error_analyzer import analyze
from reports import count_results, export_csv, fetch_results, trend_data


def test_combined_filters_paging_chart_and_full_csv(storage):
    result = analyze(503, b"{", 2100, storage)
    result.update(api_id=storage["id"], name="=Example", url="https://example.test/login", method="GET")
    rows = [dict(result, checked_at=f"2026-03-01T10:00:{i:02}+00:00") for i in range(25)]
    database.save_results(rows + [dict(rows[0], actual_status=None), dict(rows[0], url="/other"),
                                 dict(rows[0], checked_at="2025-01-01"), dict(rows[0], failure_type=[]),
                                 dict(rows[0], response_time_ms=1000)])
    filters = dict(search="/login", start="2026-03-01", end="2026-03-02", status="5xx",
                   over=1000, failure="Malformed JSON")
    assert count_results(filters) == 25
    assert len(fetch_results(filters, page=1)) == 20
    assert len(fetch_results(filters, page=2)) == 5
    assert fetch_results(filters, oldest=True, page=1)[0]["checked_at"] == rows[0]["checked_at"]
    assert count_results(dict(filters, status=503)) == 25
    assert count_results({"status": "No HTTP Response"}) == 1
    assert len(trend_data(filters, 25)) == 25
    csv = pd.read_csv(io.BytesIO(export_csv(filters)))
    assert len(csv) == 25 and set(csv["API Name"]) == {"'=Example"}


def test_thousands_of_checks_are_paged_and_aggregated(storage):
    result = analyze(200, b"{}", 10, storage)
    result.update(api_id=storage["id"], name="Sample", url=storage["url"], method="GET",
                  checked_at="2026-03-01T10:00:00+00:00")
    database.save_results([result] * 2001)
    filters = {"search": "/items", "status": "2xx"}
    count = count_results(filters)
    assert count == 2001
    assert len(fetch_results(filters, page=100)) == 20
    assert len(fetch_results(filters, page=101)) == 1
    assert trend_data(filters, count) == [{"time": "2026-03-01", "ms": 10}]
