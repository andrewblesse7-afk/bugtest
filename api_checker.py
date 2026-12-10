"""Run independent checks, using one client per endpoint to isolate cookies."""
import asyncio
from datetime import datetime, timezone
from time import perf_counter

import httpx

from error_analyzer import analyze


async def check_one(api, token="", transport=None):
    timeout = api["timeout"]
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    body = None
    if api["method"] == "POST" and api.get("request_body"):
        headers["Content-Type"] = "application/json"
        body = api["request_body"].encode("utf-8")
    checked_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    async with httpx.AsyncClient(transport=transport, timeout=timeout) as client:
        start = perf_counter()
        status, content, error = None, b"", None
        try:
            async with asyncio.timeout(timeout):
                response = await client.request(api["method"], api["url"], headers=headers, content=body)
            status, content = response.status_code, response.content
        except (httpx.TimeoutException, TimeoutError):
            error = "Timeout"
        except (httpx.RequestError, httpx.InvalidURL):
            error = "Connection Error"
        elapsed_ms = (perf_counter() - start) * 1000
    result = analyze(status, content, elapsed_ms, api, error)
    result.update(api_id=api["id"], name=api["name"], url=api["url"],
                  method=api["method"], checked_at=checked_at)
    return result


async def check_many(apis, tokens=None, transport=None):
    tokens = tokens or {}
    slots = asyncio.Semaphore(5)

    async def limited(api):
        async with slots:
            return await check_one(api, tokens.get(api["id"], ""), transport)

    return await asyncio.gather(*(limited(api) for api in apis))
