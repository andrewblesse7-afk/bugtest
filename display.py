import json
import pandas as pd

COLUMNS = {"checked_at":"Date and Time (UTC)", "name":"API Name", "url":"URL",
    "method":"HTTP Method", "actual_status":"HTTP Status", "expected_status":"Expected Status",
    "response_time_ms":"Response Time (ms)", "success":"Test Result",
    "failure_types":"Failure Type", "recommendation":"Recommendation",
    "json_validation":"JSON Validation", "is_demo":"Data Source"}


def table(rows):
    frame = pd.DataFrame(rows,columns=COLUMNS)
    frame["actual_status"] = frame["actual_status"].astype("Int64")
    frame["success"] = frame["success"].map({True:"Passed",False:"Failed"})
    frame["is_demo"] = frame["is_demo"].eq(1).map({True:"Demo Data",False:"Real Data"})
    frame["failure_types"] = frame["failure_types"].map(
        lambda p: ", ".join(json.loads(p) if isinstance(p,str) else p))
    return frame.rename(columns=COLUMNS)


def csv_bytes(rows):
    frame = table(rows)
    for col in ("API Name","URL"):
        frame[col] = frame[col].map(
            lambda s: "'"+s if s.lstrip().startswith(("=","+","-","@")) else s)
    return frame.to_csv(index=False).encode("utf-8-sig")
