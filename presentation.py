import json

import pandas as pd

LABELS = {
    "is_demo": "Data Source", "checked_at": "Date and Time (UTC)", "name": "API Name", "url": "URL",
    "method": "HTTP Method", "actual_status": "HTTP Status", "expected_status": "Expected Status",
    "status_category": "HTTP Category", "response_time_ms": "Response Time (ms)",
    "json_validation": "JSON Validation", "success": "Test Result",
    "failure_type": "Failure Type", "recommendation": "Recommendation",
}


def result_table(rows):
    frame = pd.DataFrame(rows, columns=LABELS)
    frame["is_demo"] = frame["is_demo"].eq(1).map({True: "Demo Data", False: "Real Data"})
    frame["success"] = frame["success"].map({True: "Passed", False: "Failed"})
    frame["actual_status"] = frame["actual_status"].astype("Int64")
    frame["response_time_ms"] = pd.to_numeric(frame["response_time_ms"]).round(2)
    frame["failure_type"] = frame["failure_type"].map(problem_text)
    return frame.rename(columns=LABELS)


def problem_text(value):
    if isinstance(value, str):
        value = json.loads(value)
    return ", ".join(value) or "None"
