from time import perf_counter

import httpx

from analyzer import analyze_response


def check_api(
    url: str,
    expected_status: int = 200,
    expect_json: bool = True,
    timeout: float = 10,
    max_response_time_ms: float = 2000,
) -> dict:
    if timeout <= 0 or max_response_time_ms <= 0:
        raise ValueError("Timeout and maximum response time must be positive.")

    actual_status = None
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        start = perf_counter()
        try:
            response = client.get(url)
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
        "actual_status": actual_status,
        "expected_status": expected_status,
        "response_time_ms": response_time_ms,
        "success": not problems,
        "failure_types": problems,
    }
