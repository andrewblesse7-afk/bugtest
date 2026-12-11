"""Measure live requests. Ground truth is specified before each experiment."""
import asyncio
from time import perf_counter
from pathlib import Path
import pandas as pd

from api_checker import check_api, check_all

SCENARIOS = [
    ("success", set()), ("server-error", {"Unexpected HTTP Status","Server Error"}),
    ("not-found", {"Unexpected HTTP Status","Client Error"}),
    ("unauthorized", {"Unexpected HTTP Status","Client Error"}),
    ("slow", {"Slow Response"}), ("timeout", {"Timeout"}),
    ("invalid-json", {"Malformed JSON"}),
    ("unavailable", {"Unexpected HTTP Status","Server Error"}),
]


def metrics(truth, predicted):
    faulty = sum(bool(t) for t in truth)
    healthy = len(truth)-faulty
    return dict(
        detection_rate=sum(bool(t) and bool(p) for t,p in zip(truth,predicted))/faulty,
        classification_accuracy=sum(bool(t) and t==set(p) for t,p in zip(truth,predicted))/faulty,
        false_positive_rate=sum(not t and bool(p) for t,p in zip(truth,predicted))/healthy)


def main():
    endpoints = [dict(id=i,name=path,url="http://127.0.0.1:8765/"+path,method="GET",
        expected_status=200,expect_json=True,timeout=.15 if path=="timeout" else 5,
        max_response_time_ms=150 if path=="slow" else 2000,request_body=None)
        for i,(path,truth) in enumerate(SCENARIOS)]
    if not check_api(endpoints[0]["url"])["success"]:
        raise RuntimeError("Start test_api on port 8765.")
    summaries, observations = [], []
    truth = [labels for path,labels in SCENARIOS]
    for mode in ["Basic sync","Full sync","Full async"]:
        start = perf_counter()
        if mode=="Full async":
            rows = asyncio.run(check_all(endpoints))
        else:
            rows = [check_api(a["url"],timeout=a["timeout"],
                max_response_time_ms=a["max_response_time_ms"],
                expect_json=mode!="Basic sync") for a in endpoints]
        elapsed = perf_counter()-start
        predictions = []
        for api,row in zip(endpoints,rows):
            labels = row["failure_types"]
            if mode=="Basic sync":
                labels = []
                if row["actual_status"] is None:
                    labels = ["No HTTP Response"]
                elif row["actual_status"] != 200:
                    labels = ["Unexpected HTTP Status"]
            predictions.append(labels)
            observations.append(dict(mode=mode,scenario=api["name"],problems="|".join(labels)))
        summaries.append(dict(mode=mode,seconds=elapsed,**metrics(truth,predictions)))
    Path("research-results").mkdir(exist_ok=True)
    pd.DataFrame(observations).to_csv("research-results/observations.csv",index=False)
    frame = pd.DataFrame(summaries)
    frame.to_csv("research-results/metrics.csv",index=False)
    print(frame.to_string(index=False))


if __name__ == "__main__":
    main()
