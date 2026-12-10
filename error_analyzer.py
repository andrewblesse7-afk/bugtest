"""Classify one observation without sending requests or writing to storage."""
import json

CATEGORIES = {
    1: "Informational", 2: "Success", 3: "Redirection",
    4: "Client Error", 5: "Server Error",
}
STATUS_HINTS = {
    400: "Check request parameters.", 401: "Check authentication credentials.",
    403: "Check user permissions.", 404: "Check the endpoint URL.",
    405: "Check the HTTP method.", 408: "Check request timeout settings.",
    429: "Check API rate limits.", 500: "Check backend logs.",
    502: "Check gateway configuration.", 503: "Check server availability.",
    504: "Check gateway timeout settings.",
}
CATEGORY_HINTS = {
    1: "Check whether a final response was expected.",
    2: "Check the endpoint's success status contract.",
    3: "Check the redirect destination.",
    4: "Review the request against the API documentation.",
    5: "Review the service health and backend logs.",
}
HINTS = {
    "Unexpected Status": "Check the expected API behaviour.",
    "Malformed JSON": "Check the API response format.",
    "Slow Response": "Investigate server performance.",
    "Timeout": "Check network connectivity and server load.",
    "Connection Error": "Check the server address and network connection.",
}


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def analyze(status, content, elapsed_ms, api, error=None):
    problems = []
    hints = []
    validation = "Not checked"
    category = None
    if status is None:
        problems.append(error)
    else:
        group = status // 100
        category = CATEGORIES.get(group, "Unknown")
        if status != api["expected_status"]:
            problems.append("Unexpected Status")
            if group in (4, 5):
                problems.append(category)
            hints.append(STATUS_HINTS.get(status, CATEGORY_HINTS.get(group, "Review the HTTP status.")))
        if api["expect_json"]:
            try:
                json.loads(content, parse_constant=reject_constant)
                validation = "Valid"
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError, RecursionError):
                validation = "Invalid"
                problems.append("Malformed JSON")
        if elapsed_ms > api["max_response_time_ms"]:
            problems.append("Slow Response")
    hints.extend(HINTS[problem] for problem in problems if problem in HINTS)
    return {
        "actual_status": status, "expected_status": api["expected_status"],
        "status_category": category, "response_time_ms": elapsed_ms,
        "success": not problems, "json_validation": validation,
        "failure_type": problems, "recommendation": " ".join(hints),
    }
