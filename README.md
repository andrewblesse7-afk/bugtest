# API Failure Detection and Analysis System

Local teaching application for checking HTTP endpoints and reviewing their history.

Use Python 3.11+ with SQLite JSON support. From the project root run
`python -m venv .venv`. Activate with `source .venv/bin/activate` on macOS/Linux
or `.\.venv\Scripts\Activate.ps1` in Windows PowerShell.
Install packages with `python -m pip install -r requirements.txt`.

## Start locally

Use two terminals in the project directory with the environment activated in each.
Start the controlled FastAPI server in the first terminal.

```bash
python -m uvicorn demo_server:app --host 127.0.0.1 --port 8765 --no-access-log
```

Open http://127.0.0.1:8765/docs for the interactive API documentation.
Start the Streamlit interface in the second terminal.

```bash
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Open http://127.0.0.1:8501 and keep both terminals running. Stop each process with Ctrl+C.

## Instructor walkthrough

1. Open **API Testing** and select **Load Demo APIs** twice. A fresh database should contain nine distinct method/URL pairs. The loader reuses saved settings and can restore matching archived endpoints.
2. Select **Test All APIs** and review the POST confirmation. This runs all active endpoints, including those outside the search. Use only APIs you have permission to check.
3. GET and POST on `/success` should pass. The server simulates 401, 404, 500 and 503, a slow response, a timeout and a malformed JSON response. A connection error can indicate that the fixture server is offline.
4. Edit GET `/not-found`, set Expected HTTP Status to 404 and run Test API. A matching status passes the status rule. Format and latency checks still apply.
5. The **Dashboard** uses each active endpoint's most recent real check. Untested APIs have a separate count. The mean uses received responses. The pass chart counts checked APIs, and each issue contributes separately to the failure chart. The trend shows daily averages. Archiving an endpoint retains its history.
6. In **History & Reports**, select **Generate Demo History**. It replaces the synthetic sample with 10,000 rows over the last 12 months. Browse page 500, then search for `/success`, choose 5xx, Server Error and Over 2000 ms. Filters combine. Reset Filters restores the full selection.
7. Select **Export CSV** then **Download CSV** for all matching rows in date order. The table loads 20 records per page. Above 200 matches the chart plots daily means. Charts exclude attempts without HTTP responses. Custom date boundaries include both selected days in UTC.
8. Select **Clear Demo Data**. Real observations, including HTTP requests to local fixtures, remain available under Real Data. Generating history also works without a running HTTP server.

## Configuration and data

SQLite creates monitor.db on startup. Set MONITOR_DB to choose another file. This is a local single-user application.
Use non-secret API names, addresses and optional JSON bodies. These are stored on disk.
Enter bearer tokens only in the HTTPS password field. Tokens are held in Streamlit session memory.
Re-enter credentials after editing an API or starting a new session. History stores a snapshot of the
name, URL, method, expected status and findings. Request and response bodies are omitted from reports.

The timeout is in seconds. Interactive checks apply an overall deadline as well as HTTPX network timeouts.
The synchronous comparison uses HTTPX operation timeouts. Maximum Response Time is in milliseconds.
Only values above that limit are slow. Elapsed time includes reading the response or waiting for a network failure.
The batch limit is five concurrent requests. Local fixture requests bypass system proxies.
TLS verification is enabled and redirects are inspected at the original address.

## Tests

Run `python -m pytest -q`. Tests use HTTPX mock transports and temporary SQLite databases.
They cover response rules, POST consent, network failures, concurrent checks, snapshots, rollback,
combined filters, pagination, CSV and demo cleanup.

## Research

How effectively can an API monitoring system detect and classify failures compared to a basic HTTP status checker?

With the local test server running, use the following command to authorize three local POST requests
to /success, one for each method of comparison.

```bash
python research.py --confirm-post
```

The runner reads the ground truth from scenarios.csv and sends fresh requests for each of 11 scenarios.
The basic checker flags missing responses and codes outside 2xx. Full sync and Full async use the same
status expectations, JSON rules and time thresholds. The experiment is independent of the SQLite history.
Each run replaces experiment-output/observations.csv and experiment-output/metrics.csv.

| Metric | Definition |
| --- | --- |
| Failure Detection Rate | Fraction of the eight faulty cases flagged |
| Classification Accuracy | Fraction of the eight faulty cases with an exact match of all issue labels |
| False Positive Rate | Fraction of the three healthy cases flagged |
| Execution Time | Wall-clock seconds for one pass, including client creation and excluding scoring and CSV writing |

Basic uses only generic labels, so the exact-label metric gives it zero credit even when it detects
a failure. Compare detection separately. Timing varies with machine load and the controlled sample
only describes these scenarios.

## Project map

- app.py routes requests to the three Streamlit scripts in pages/.
- checker.py builds requests and calls analysis_rules.py to classify results and suggest checks.
- storage.py manages SQLite transactions. reports.py applies SQL filters and presentation.py formats rows.
- demo_server.py serves the fixtures. demo.py defines their settings and generates synthetic observations.
- research.py reads scenarios.csv and writes measured comparisons. tests/ contains the offline suite.
