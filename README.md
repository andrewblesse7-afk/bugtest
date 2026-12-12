# API Failure Detection and Analysis System

The goal of this student project is to build a web application that checks HTTP APIs.
Users will be able to compare responses with expected results, review possible causes of failures, and track checks over time.

## Run a GET check

Use Python 3.11 or newer (tested on Python 3.12). From the project folder:

```bash
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on Linux/macOS or
`.\.venv\Scripts\Activate.ps1` in Windows PowerShell, then install dependencies:

```bash
python -m pip install -r requirements.txt
```

Open Python in this folder and call the checker with an endpoint you have permission to test:

```python
from api_checker import check_api

result = check_api(
    url="http://127.0.0.1:8765/success",
    expected_status=200,
    expect_json=True,
    timeout=10,
    max_response_time_ms=2000,
)
print(result)
```

This example requires a server listening at the given address.
The result includes the received status, elapsed milliseconds, success and all detected problems.
A failed request has `actual_status=None` and a Timeout or Connection Error label.
Elapsed time includes reading the response body. For failed requests, it measures the wait before failure.
HTTPX applies the timeout in seconds to network operations, including connection and reading.
Redirects are returned for status comparison, and TLS certificates are verified.

Run the existing automated tests with:

```bash
python -m pytest -q
```

## Web application

After installing requirements, start the interface:

```bash
python -m streamlit run app.py --server.address 127.0.0.1
```

Open the address printed by Streamlit. In a separate activated terminal, start the fixtures:

```bash
python -m uvicorn test_api:app --host 127.0.0.1 --port 8765
```

The interactive route documentation is available at http://127.0.0.1:8765/docs.
The fixtures include /success, /server-error, /not-found, /unauthorized, /slow,
/timeout, /invalid-json and /unavailable. POST is supported on /success.

## Instructor walkthrough

1. On API Testing, click Load Demo APIs. Repeating this action reuses saved URLs.
2. Select Test All APIs. The application sends real requests with at most five in flight.
   To demonstrate POST, add a POST endpoint for /success, then confirm before running.
3. Dashboard displays the latest real check per active endpoint. It includes unchecked
   endpoints, daily response averages, pass/fail distribution and failure counts.
4. On History & Reports, click Generate Demo History. It creates 10,000 synthetic checks
   over the preceding 365 days. Repeating this action replaces existing synthetic history.
5. Search for /success and combine HTTP status 5xx, Slow Response and Over 2000 ms.
   Inspect another page and prepare a CSV export. CSV includes all matching results.
6. Choose Real Data or Demo Data to filter the source. Clear Demo Data deletes synthetic
   checks. The saved APIs and real observations remain available.

## Data handling

The local SQLite file is monitor.db. API_MONITOR_DB can select another database file.
Deleting an endpoint archives it. Saved results retain the endpoint name, method and URL
from the time of the request. Timestamps and date filters use UTC.
Tables fetch 20 rows per page using SQL. Charts use daily aggregates.
Tokens live in session memory and require HTTPS. Re-enter a token when editing an API.
Use non-secret names, URLs and request bodies. These configuration values are stored locally.
This is a local, single-user teaching application.

## Research

Run the fixture server, then:

```bash
python research.py
```

For another local port, use `python research.py --base-url http://127.0.0.1:8766`.
SCENARIOS in research.py contains ground-truth labels before requests are run.
The basic checker compares HTTP status and handles missing responses. Full checks also
evaluate JSON and latency. Each mode sends its own real requests to the same scenarios.
Synthetic history is never read by this experiment.

Failure detection rate counts detected faulty scenarios divided by known faulty scenarios.
Classification accuracy requires an exact match of the entire problem set on faulty cases.
False positive rate counts flagged healthy scenarios divided by known healthy scenarios.
Execution time includes client setup and all requests. The synchronous and asynchronous
full checks use the same rules. Repeat runs to study timing variation.

Results are written to research-results/observations.csv and metrics.csv.
Each run overwrites these local output files. This small, controlled scenario set supports
a classroom demonstration, and broader claims require additional measured scenarios.

## Modules

- analyzer.py compares status, JSON and response time.
- api_checker.py sends requests and controls concurrency.
- recommendations.py maps findings to possible troubleshooting actions.
- database.py stores endpoints and queries results.
- demo.py creates repeatable endpoint presets and synthetic history.
- app.py and pages/ provide the Streamlit interface.
- display.py formats result tables and CSV.
- test_api.py provides the independent fixture server.
- research.py compares the approaches using real requests.

Run `python -m pytest -q` for offline tests using mock HTTP transport and temporary databases.

For a local installation, use Python 3.11+ with SQLite JSON functions.
The standard Python distribution includes asyncio, json and sqlite3.
Run commands from the project root after activating the virtual environment.
Keep local credentials and SQLite files outside version control.
