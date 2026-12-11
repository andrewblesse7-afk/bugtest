# API Failure Detection and Analysis System

The goal of this student project is to build a web application that checks HTTP APIs.
Users will be able to compare responses with expected results, review possible causes of failures, and track checks over time.

## Run a GET check

Use Python 3.10 or newer. From the project folder:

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
