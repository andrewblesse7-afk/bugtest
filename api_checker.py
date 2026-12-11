import asyncio
from datetime import datetime, timezone
from recommendations import suggestions
from time import perf_counter

import httpx

from analyzer import analyze_response


async def check_api_async(
    url: str,
    expected_status: int = 200,
    expect_json: bool = True,
    timeout: float = 10,
    max_response_time_ms: float = 2000,
    method: str = "GET",
    request_body=None,
    token: str = "",
    confirmed: bool = False,
) -> dict:
    if timeout <= 0 or max_response_time_ms <= 0:
        raise ValueError("Timeout and maximum response time must be positive.")

    if method not in ("GET", "POST"):
        raise ValueError("Choose GET or POST.")
    if method == "POST" and not confirmed:
        raise ValueError("Confirm POST before sending.")
    if token and not url.startswith("https://"):
        raise ValueError("Bearer tokens require HTTPS.")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    checked_at = datetime.now(timezone.utc).isoformat()
    actual_status = None
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        start = perf_counter()
        try:
            response = await client.request(method, url, json=request_body, headers=headers)
        except httpx.TimeoutException:
            problems = ["Timeout"]
        except (httpx.RequestError, httpx.InvalidURL):
            problems = ["Connection Error"]
        else:
            actual_status = response.status_code
            problems = []
        response_time_ms = (perf_counter() - start) * 1000

    if actual_status is not None:
        problems = analyze_response(
            actual_status,
            expected_status,
            response.text,
            expect_json,
            response_time_ms,
            max_response_time_ms,
        )

    return {
        "checked_at": checked_at,
        "recommendation": suggestions(problems, actual_status),
        "json_validation": "Not checked" if not expect_json or actual_status is None else
                           "Invalid" if "Malformed JSON" in problems else "Valid",
        "actual_status": actual_status,
        "expected_status": expected_status,
        "response_time_ms": response_time_ms,
        "success": not problems,
        "failure_types": problems,
    }


async def check_all(apis, tokens=None, confirmed=False):
    tokens = tokens or {}
    semaphore = asyncio.Semaphore(5)

    async def run(api):
        async with semaphore:
            result = await check_api_async( api["url"], api["expected_status"], bool(api["expect_json"]),
                api["timeout"], api["max_response_time_ms"], api["method"],
                api["request_body"], tokens.get((api["id"], api["url"]), ""), confirmed)
            return dict(result, api_id=api["id"], name=api["name"],
                        url=api["url"], method=api["method"])

    return await asyncio.gather(*(run(api) for api in apis))


def check_api(*args, **kwargs):
    return asyncio.run(check_api_async(*args, **kwargs))
