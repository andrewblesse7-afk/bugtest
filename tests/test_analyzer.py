import pytest

from error_analyzer import analyze

API = dict(expected_status=200, expect_json=True, max_response_time_ms=100)


@pytest.mark.parametrize("code,category", [
    (100, "Informational"), (201, "Success"), (302, "Redirection"),
    (404, "Client Error"), (500, "Server Error"),
])
def test_matching_status_can_pass(code, category):
    result = analyze(code, b"{}", 100, dict(API, expected_status=code))
    assert result["success"]
    assert result["status_category"] == category


def test_reports_every_problem():
    result = analyze(503, b"{", 101, API)
    assert result["failure_type"] == [
        "Unexpected Status", "Server Error", "Malformed JSON", "Slow Response"
    ]
    assert "Check server availability." in result["recommendation"]
    assert result["json_validation"] == "Invalid"


def test_json_is_optional():
    assert analyze(200, b"html", 1, dict(API, expect_json=False))["success"]
