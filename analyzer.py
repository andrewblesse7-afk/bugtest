import json


def status_matches(actual_status: int, expected_status: int) -> bool:
    return actual_status == expected_status


def classify_status(actual_status: int, expected_status: int) -> list[str]:
    if status_matches(actual_status, expected_status):
        return []

    problems = ["Unexpected HTTP Status"]
    if 400 <= actual_status < 500:
        problems.append("Client Error")
    elif 500 <= actual_status < 600:
        problems.append("Server Error")
    return problems


def classify_response_time(response_time_ms: float, max_response_time_ms: float) -> list[str]:
    if response_time_ms > max_response_time_ms:
        return ["Slow Response"]
    return []


def _reject_json_constant(value: str):
    raise json.JSONDecodeError("Invalid JSON constant", value, 0)


def classify_json(response_text: str, expect_json: bool) -> list[str]:
    if not expect_json:
        return []

    try:
        json.loads(response_text, parse_constant=_reject_json_constant)
    except json.JSONDecodeError:
        return ["Malformed JSON"]
    return []


def analyze_response(
    actual_status: int,
    expected_status: int,
    response_text: str,
    expect_json: bool,
    response_time_ms: float,
    max_response_time_ms: float,
) -> list[str]:
    problems = classify_status(actual_status, expected_status)
    problems.extend(classify_json(response_text, expect_json))
    problems.extend(classify_response_time(response_time_ms, max_response_time_ms))
    return problems
