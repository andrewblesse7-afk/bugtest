import asyncio
import json
from urllib.parse import parse_qsl, urlsplit

import httpx
import streamlit as st

import database
from demo import load_demo_apis
from api_checker import check_many
from error_analyzer import reject_constant
from presentation import result_table


def validate(name, url, method, body, token):
    if not name.strip():
        raise ValueError("Enter an API name.")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None or parts.fragment:
        raise ValueError("Use an HTTP(S) URL without embedded credentials or a fragment.")
    httpx.URL(url)
    private_keys = {"key", "api_key", "apikey", "token", "access_token", "password", "signature"}
    if any(key.lower() in private_keys for key, _ in parse_qsl(parts.query)):
        raise ValueError("Remove credentials from the URL. Use the access token field.")
    if token and (not token.isascii() or not token.isprintable() or " " in token):
        raise ValueError("Enter a token without whitespace or control characters.")
    if method == "POST" and body:
        json.loads(body, parse_constant=reject_constant)


@st.dialog("Endpoint configuration")
def editor(existing=None):
    item = existing or {}
    with st.form("endpoint"):
        name = st.text_input("API Name", item.get("name", ""))
        url = st.text_input("API URL", item.get("url", ""), help="Use a public, credential-free URL and name.")
        method = st.selectbox("HTTP Method", ["GET", "POST"], index=int(item.get("method") == "POST"))
        expected = st.number_input("Expected HTTP Status", 100, 599, item.get("expected_status", 200))
        expect_json = st.selectbox("Expected JSON Response", ["Yes", "No"], index=int(not item.get("expect_json", True)))
        timeout = st.number_input("Timeout (seconds)", 0.1, 300.0, float(item.get("timeout", 10)))
        threshold = st.number_input("Maximum Response Time (ms)", 1, 300000, int(item.get("max_response_time_ms", 2000)))
        token = st.text_input("Access Token (optional)", type="password",
                              help="Kept only in this session. Re-enter when editing to keep authentication. Requires HTTPS.")
        body = st.text_area("JSON Body for POST (optional)", item.get("request_body") or "",
                            help="Saved in SQLite. Use only non-secret test data.")
        if st.form_submit_button("Save API"):
            try:
                url = url.strip()
                validate(name, url, method, body, token)
                if token and urlsplit(url).scheme != "https":
                    raise ValueError("Use HTTPS with an access token.")
            except (ValueError, httpx.InvalidURL, RecursionError):
                st.error("Check the API name, HTTP(S) URL, token format and JSON body. Tokens require HTTPS.")
                return
            api = dict(name=name.strip(), url=url, method=method, expected_status=expected,
                       expect_json=expect_json == "Yes", timeout=timeout, max_response_time_ms=threshold,
                       request_body=body if method == "POST" else None)
            api_id = database.save_api(api, item.get("id"))
            if existing:
                st.session_state.tokens.pop((api_id, existing["url"]), None)
            st.session_state.tokens[(api_id, url)] = token
            st.rerun()


def run_checks(apis):
    with st.spinner("Checking endpoints…"):
        tokens = {a["id"]: st.session_state.tokens.get((a["id"], a["url"]), "") for a in apis}
        results = asyncio.run(check_many(apis, tokens))
        database.save_results(results)
    st.session_state.last_run = results
    st.rerun()


@st.dialog("Confirm POST requests")
def confirm_run(apis):
    st.write("These POST requests may change data on the server. Confirm you have permission to send them.")
    st.table([{"API Name": a["name"], "URL": a["url"]} for a in apis if a["method"] == "POST"])
    if st.button("Confirm and run checks"):
        run_checks(apis)


def start_checks(apis):
    if any(a["method"] == "POST" for a in apis):
        confirm_run(apis)
    else:
        run_checks(apis)


st.title("API Testing")
st.caption("Test only endpoints you have permission to check.")
st.session_state.setdefault("tokens", {})
if st.button("Load Demo APIs"):
    load_demo_apis()
    st.success("Local demo endpoints are ready. Start the FastAPI server on port 8765, then select Test All APIs.")
if st.button("Add API"):
    editor()
search = st.text_input("Search saved APIs by name or URL")
apis = database.list_apis(search)
if apis:
    st.dataframe([{k: a[k] for k in ("name", "url", "method", "expected_status")} for a in apis],
                 hide_index=True)
    by_id = {a["id"]: a for a in apis}
    selected = st.selectbox("Select API", list(by_id), format_func=lambda i: f"{by_id[i]['name']} (#{i})")
    api = by_id[selected]
    edit, delete, test = st.columns(3)
    if edit.button("Edit API"):
        editor(api)
    if delete.button("Delete API", help="Archive this endpoint and keep its check history."):
        database.archive_api(selected)
        st.session_state.tokens.pop((selected, api["url"]), None)
        st.rerun()
    if test.button("Test API"):
        start_checks([api])
else:
    st.info("No matching APIs." if search else "Add an API to run your first check.")
all_apis = database.list_apis() if search else apis
if st.button("Test All APIs", disabled=not all_apis, help="Includes all active APIs, regardless of search."):
    start_checks(all_apis)
if "last_run" in st.session_state:
    st.subheader("Last run in this session")
    st.dataframe(result_table(st.session_state.last_run), hide_index=True)
