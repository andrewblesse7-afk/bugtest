import asyncio

import httpx
import pytest

from api_checker import check_many, check_one

API = dict(id=1, name="Example", url="https://test.example/check", method="GET",
           timeout=1, max_response_time_ms=1000, expected_status=200, expect_json=True)


@pytest.mark.parametrize("exception,problem", [
    (httpx.ReadTimeout, "Timeout"), (httpx.ConnectError, "Connection Error"),
])
def test_transport_errors(exception, problem):
    def fail(request):
        raise exception("unreachable")
    result = asyncio.run(check_one(API, transport=httpx.MockTransport(fail)))
    assert result["actual_status"] is None
    assert result["failure_type"] == [problem]
    assert result["recommendation"]


def test_post_sends_body_and_token():
    def handler(request):
        assert request.headers["authorization"] == "Bearer example"
        assert request.content == b'{"value":1}'
        return httpx.Response(200, json={})
    api = dict(API, method="POST", request_body='{"value":1}')
    result = asyncio.run(check_one(api, "example", httpx.MockTransport(handler)))
    assert result["success"]
    assert "request_body" not in result and "token" not in result


def test_batch_limits_concurrency_and_finishes_after_failure():
    active = peak = 0

    async def handler(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(.01)
        active -= 1
        if request.url.path == "/0":
            raise httpx.ConnectError("offline")
        return httpx.Response(200, json={})

    apis = [dict(API, id=i, url=f"https://test.example/{i}") for i in range(8)]
    results = asyncio.run(check_many(apis, transport=httpx.MockTransport(handler)))
    assert peak == 5
    assert sum(r["success"] for r in results) == 7
