import asyncio
import json
import pytest
import httpx
import database
from api_checker import check_api, check_all
from analyzer import analyze_response
from demo import load_apis, generate_history


@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv("API_MONITOR_DB",str(tmp_path/"test.db"))
    database.initialize()
    load_apis()


def test_combined_analysis():
    assert analyze_response(503,200,"{",True,3000,2000) == [
        "Unexpected HTTP Status","Server Error","Malformed JSON","Slow Response"]
    assert analyze_response(404,404,"text",False,2000,2000) == []


def test_requests_and_concurrency(storage, monkeypatch):
    original = httpx.AsyncClient
    active = peak = 0

    async def handler(request):
        nonlocal active, peak
        active += 1
        peak = max(peak,active)
        await asyncio.sleep(.01)
        active -= 1
        if request.url.path == "/timeout":
            raise httpx.ReadTimeout("timeout")
        if request.url.path == "/unavailable":
            raise httpx.ConnectError("offline")
        return httpx.Response(200,json={"ok":True})

    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw: original(transport=httpx.MockTransport(handler),**kw))
    results = asyncio.run(check_all(database.apis()))
    assert peak == 5 and len(results)==8
    assert sum(r["success"] for r in results)==6
    with pytest.raises(ValueError):
        check_api("http://example.test",method="POST")
    assert check_api("http://example.test",method="POST",confirmed=True)["success"]


def test_storage_filters_and_demo(storage):
    api = database.apis()[0]
    row = dict(api_id=api["id"],name=api["name"],url=api["url"],method="GET",
        checked_at="2026-01-01T00:00:00+00:00",actual_status=503,expected_status=200,
        response_time_ms=3000,success=False,failure_types=["Server Error","Slow Response"],
        recommendation="Review logs.",json_validation="Valid")
    database.save_results([row]*25)
    database.save_api(dict(api,name="Changed"),api["id"])
    database.archive(api["id"])
    f = dict(search="/success",status="5xx",failure="Slow Response",over=2000,source="Real Data")
    assert database.count(f)==25
    assert len(database.history(f,page=2))==5
    assert database.history(f)[0]["name"]==row["name"]
    assert database.trend(f)[0]["milliseconds"]==3000
    generate_history(); generate_history()
    assert database.count({"source":"Demo Data"})==10000
    database.clear_demo()
    assert database.count({})==25
