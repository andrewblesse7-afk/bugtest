"""Compare status-only and full checks against the local demo server."""
import asyncio
import csv
from pathlib import Path
from time import perf_counter

import httpx
import pandas as pd

from api_checker import check_many
from error_analyzer import analyze

BASE = "http://127.0.0.1:8765"
SCENARIOS = Path(__file__).parent / "research" / "scenarios.csv"


def load_cases():
    apis, truth = [], []
    with SCENARIOS.open() as file:
        for index, row in enumerate(csv.DictReader(file)):
            apis.append(dict(id=index, name=row["name"], url=BASE + row["path"], method="GET",
                             expected_status=int(row["expected_status"]), expect_json=True,
                             timeout=float(row["timeout"]), max_response_time_ms=float(row["max_response_time_ms"])))
            truth.append(set(filter(None, row["expected_problems"].split("|"))))
    return apis, truth


def basic_checker(status, expected):
    if status is None:
        return ["No HTTP Response"]
    if status != expected:
        return ["Unexpected Status"]
    return []


def synchronous_run(apis, basic):
    results = []
    for api in apis:
        with httpx.Client(timeout=api["timeout"]) as client:
            start = perf_counter()
            status, body, error = None, b"", None
            try:
                response = client.get(api["url"])
                status, body = response.status_code, response.content
            except httpx.TimeoutException:
                error = "Timeout"
            except httpx.RequestError:
                error = "Connection Error"
            elapsed = (perf_counter() - start) * 1000
        if basic:
            results.append(basic_checker(status, api["expected_status"]))
        else:
            results.append(analyze(status, body, elapsed, api, error)["failure_type"])
    return results


def scores(truth, predicted):
    failures = sum(bool(t) for t in truth)
    healthy = len(truth) - failures
    detected = sum(bool(t) and bool(p) for t, p in zip(truth, predicted, strict=True))
    false_alarms = sum(not t and bool(p) for t, p in zip(truth, predicted))
    correct = sum(bool(t) and t == set(p) for t, p in zip(truth, predicted))
    return {"failure_detection_rate": detected / failures if failures else None,
            "classification_accuracy": correct / failures if failures else None,
            "false_positive_rate": false_alarms / healthy if healthy else None}


def main():
    apis, truth = load_cases()
    # Abort if the fixture server is absent instead of measuring an unrelated outage.
    probe = httpx.get(BASE + "/success", timeout=2)
    probe.raise_for_status()
    if probe.json() != {"ok": True}:
        raise RuntimeError("Start the project's FastAPI test server on port 8765.")
    rows, summary = [], []
    for mode in ("Basic sync", "Full sync", "Full async"):
        start = perf_counter()
        if mode == "Full async":
            predicted = [row["failure_type"] for row in asyncio.run(check_many(apis))]
        else:
            predicted = synchronous_run(apis, basic=mode == "Basic sync")
        duration = perf_counter() - start
        summary.append(dict(mode=mode, seconds=duration, **scores(truth, predicted)))
        for api, labels in zip(apis, predicted):
            rows.append(dict(mode=mode, scenario=api["name"], observed="|".join(labels)))
    output = Path("research-results")
    output.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(output / "observations.csv", index=False)
    metrics = pd.DataFrame(summary)
    metrics.to_csv(output / "metrics.csv", index=False)
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    main()
