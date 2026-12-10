# API Failure Detection and Analysis System

A local Streamlit application for checking configured GET and POST endpoints. It compares each response with the endpoint's expected status, JSON requirement and latency budget, then saves the result in SQLite. The dashboard reads saved observations when the page runs. Checks run on demand.

## Install and run

Use Python 3.11 or newer. From the project root on Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open the local address printed by Streamlit. On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`. Run the following commands from the same directory in another terminal with the virtual environment activated.

```bash
python -m uvicorn test_api:app --host 127.0.0.1 --port 8765
```

The FastAPI server provides controlled examples for the walkthrough and research. Other endpoints you have permission to test can be checked independently.

## Try a check

1. Open **API Testing → Add API**. Enter a name and a URL such as `http://127.0.0.1:8765/success`. Choose GET, status 200, expected JSON Yes, timeout 2 seconds and maximum response time 1500 ms.
2. Save the API, select it and click **Test API**. The result should pass. **Test All APIs** checks every active endpoint, including those outside the search results, with at most five requests in flight. A batch containing POST starts only after confirmation.
3. Add `/invalid-json` with the same expectations. Its HTTP status matches, but JSON validation should fail. For `/slow`, use a 150 ms threshold. For `/timeout`, use a 0.2 second timeout. Other fixtures include `/not-found`, `/server-error`, `/unavailable` and `/unauthorized`. POST is supported on `/success`.
4. Open **Dashboard** to see the latest saved status per active API. Never-checked APIs have their own count. Average Response Time uses latest checks with a received HTTP response. The trend shows daily means for up to 30 dates with responses.
5. Open **History & Reports**, combine filters, and select a page of 20 rows. **Prepare CSV** followed by **Download all matching checks** exports every match in the selected order. A selection of more than 200 checks uses daily means for its chart. Timestamps and date filters use UTC.

## Interpreting results

Any expected HTTP status can pass, including 404. A mismatch adds Unexpected Status. Unexpected 4xx and 5xx responses also add Client Error and Server Error respectively. JSON validity and response time are checked independently for received responses. A single check can carry multiple labels. Suggestions describe possible next steps.

Elapsed time measures the request through receipt of the body. A timeout or connection error records elapsed wait time, an empty HTTP status and an unchecked JSON result. Charts of response latency omit checks without a received response. HTTP redirects are returned for status comparison. TLS certificate verification stays enabled.

## Data and credentials

SQLite creates `monitor.db` in the working directory on first launch. Set `API_MONITOR_DB` to choose another file. Deleting an API archives it. History keeps the name, URL, method and expected status at the time of each check. Problem labels are stored as a JSON list so SQL can match each label exactly.

Use non-secret names, URLs, query parameters and example JSON bodies. These configuration fields are stored locally. Use the password field for HTTPS bearer authentication. Re-enter the token after reconnecting or editing the API. Tokens stay in Streamlit session memory, scoped to the endpoint ID and URL. History and CSV omit request headers and bodies. Run this single-user tool locally with trusted input.

## Code map

| File | Responsibility |
| --- | --- |
| `app.py`, `pages/` | Navigation, forms, dashboard and reports |
| `api_checker.py` | HTTPX requests, timeout handling and concurrency limit |
| `error_analyzer.py` | Status comparison, JSON and latency rules, recommendations |
| `database.py` | SQLite schema, endpoint storage and result snapshots |
| `reports.py`, `presentation.py` | SQL filters, pagination, chart data and export formatting |
| `test_api.py` | Local FastAPI fixture server |
| `research_compare.py`, `research/scenarios.csv` | Comparison runner and pre-labelled cases |

## Tests

```bash
python -m pytest -q
```

The suite uses HTTPX MockTransport, temporary SQLite files and Streamlit AppTest. It runs offline. It includes simultaneous failures, an expected 404, transport errors, POST data, concurrency, endpoint archival, filtering, full CSV export and pagination over 2,001 observations.

## Research comparison

**Question:** How effectively can an API monitoring system detect and classify failures compared to a basic HTTP status checker?

With the FastAPI fixture server running on port 8765:

```bash
python research_compare.py
```

The comparison sends real GET requests for ten pre-labelled cases. Two are healthy, including an expected 404. The other eight cover HTTP failures, a status mismatch, invalid JSON, a slow response and a timeout. Ground truth stays in `research/scenarios.csv`. The basic synchronous checker reports a status mismatch or a missing response. The full synchronous and asynchronous runs use the same classification rules and cases. All modes read the response body and include client setup in total execution time.

| Metric | Definition |
| --- | --- |
| Failure Detection Rate | Flagged faulty cases divided by all known faulty cases |
| Classification Accuracy | Faulty cases with an exact match of the entire predicted problem set divided by all known faulty cases |
| False Positive Rate | Flagged healthy cases divided by all known healthy cases |
| Execution Time | Wall-clock seconds for one complete pass over the cases |

The runner writes observations and metrics to `research-results/observations.csv` and `research-results/metrics.csv`. Each run replaces those two local files. To study timing variation, keep a copy per run and repeat under comparable load. The small local fixture set demonstrates the rules and cannot establish accuracy on unrelated production APIs.

## Instructor demo

1. Start Streamlit from the project root using the install instructions above. In a second terminal in the same folder and virtual environment, run:

   ```bash
   python -m uvicorn test_api:app --host 127.0.0.1 --port 8765
   ```

   Open `http://127.0.0.1:8765/docs` to see the fixture routes.
2. On **API Testing**, click **Load Demo APIs**. This loads eight GET routes and POST on `/success`. Loading again reuses matching method/URL pairs. Run **Test All APIs**, review the POST confirmation and confirm. The batch includes every active API. Real HTTP observations appear as **Real Data**, including checks against the local demo server.
3. On **History & Reports**, click **Generate Demo History**. It creates 10,000 synthetic checks spread over the past year and selects **Demo Data**. Generating again refreshes the sample. This step works with the test server offline.
4. Try searching for `/unavailable` with HTTP Status **5xx**. Inspect the chart, select page 2 and use **Prepare CSV** to download every matching row. Use **Data Source** to switch between **Real Data**, **Demo Data** and **All**.
5. Click **Clear Demo Data** to delete synthetic checks. Select **Real Data** to view the live checks you ran earlier. Saved endpoints remain available for the next demonstration.

Dashboard metrics use real observations. The research comparison runs fresh HTTP requests against pre-labelled scenarios and reads no history from SQLite.
