import pytest

import database


@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv("API_MONITOR_DB", str(tmp_path / "test.db"))
    database.initialize()
    api = dict(name="Sample", url="https://example.test/items", method="GET",
               expected_status=200, expect_json=True, timeout=1,
               max_response_time_ms=2000, request_body=None)
    api["id"] = database.save_api(api)
    return api
