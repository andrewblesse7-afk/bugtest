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
