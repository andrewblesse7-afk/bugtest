import asyncio
import json
from urllib.parse import urlsplit, parse_qsl
import streamlit as st
import database
from demo import load_apis
from api_checker import check_all
from display import table
from analyzer import _reject_json_constant

st.title("API Testing")
st.caption("Check only APIs you have permission to test. Tokens stay in this session.")
st.session_state.setdefault("tokens", {})


@st.dialog("Save API")
def editor(api=None):
    item = api or {}
    with st.form("api"):
        name = st.text_input("API Name",item.get("name",""))
        url = st.text_input("API URL",item.get("url",""))
        method = st.selectbox("HTTP Method",["GET","POST"],index=int(item.get("method")=="POST"))
        expected = st.number_input("Expected HTTP Status",100,599,item.get("expected_status",200))
        expect_json = st.checkbox("Expected JSON Response",bool(item.get("expect_json",True)))
        timeout = st.number_input("Timeout (seconds)",.1,300.,float(item.get("timeout",10)))
        maximum = st.number_input("Maximum Response Time (ms)",1.,300000.,float(item.get("max_response_time_ms",2000)))
        token = st.text_input("Access Token",type="password",help="Re-enter when editing. Requires HTTPS.")
        body = st.text_area("JSON Body",json.dumps(item.get("request_body")) if item.get("request_body") else "")
        st.caption("Use non-secret names, URLs and request bodies. These fields are saved in SQLite.")
        if st.form_submit_button("Save"):
            try:
                parts = urlsplit(url)
                if not name.strip() or parts.scheme not in ("http","https") or not parts.hostname or parts.username or parts.fragment:
                    raise ValueError()
                if any(k.lower() in ("token","access_token","api_key","password") for k,v in parse_qsl(parts.query)):
                    raise ValueError()
                if token and (parts.scheme!="https" or not token.isascii() or not token.isprintable() or " " in token):
                    raise ValueError()
                payload = json.loads(body, parse_constant=_reject_json_constant) if body and method=="POST" else None
            except ValueError:
                st.error("Check the name, credential-free HTTP(S) URL, token and JSON body.")
                return
            data = dict(name=name.strip(),url=url,method=method,expected_status=expected,
                expect_json=expect_json,timeout=timeout,max_response_time_ms=maximum,request_body=payload)
            api_id = database.save_api(data,item.get("id"))
            if api:
                st.session_state.tokens.pop((api_id,api["url"]),None)
            st.session_state.tokens[(api_id,url)] = token
            st.rerun()


def execute(endpoints):
    with st.spinner("Checking APIs"):
        results = asyncio.run(check_all(endpoints,st.session_state.tokens,confirmed=True))
        database.save_results(results)
    st.session_state.results = results
    st.rerun()


@st.dialog("Confirm POST requests")
def confirm(endpoints):
    st.write("These requests may change server data. Confirm you have permission to send them.")
    st.table([{"Name":a["name"],"URL":a["url"]} for a in endpoints if a["method"]=="POST"])
    if st.button("Confirm and run"):
        execute(endpoints)


def run(endpoints):
    if any(a["method"]=="POST" for a in endpoints):
        confirm(endpoints)
    else:
        execute(endpoints)


if st.button("Load Demo APIs"):
    load_apis()
    st.success("Demo APIs loaded. Start the FastAPI server on port 8765.")
if st.button("Add API"):
    editor()
search = st.text_input("Search by name or URL")
endpoints = database.apis(search)
if endpoints:
    st.dataframe([{k:a[k] for k in ("name","url","method")} for a in endpoints],hide_index=True)
    index = st.selectbox("Select API",range(len(endpoints)),format_func=lambda i:endpoints[i]["name"])
    selected = endpoints[index]
    edit,delete,test = st.columns(3)
    if edit.button("Edit API"):
        editor(selected)
    if delete.button("Delete API",help="Archive the API and keep its history."):
        database.archive(selected["id"])
        st.session_state.tokens.pop((selected["id"],selected["url"]),None)
        st.rerun()
    if test.button("Test API"):
        run([selected])
else:
    st.info("No matching APIs. Add an endpoint or load the demo APIs.")
all_endpoints = database.apis()
if st.button("Test All APIs",disabled=not all_endpoints):
    run(all_endpoints)
if st.session_state.get("results"):
    st.subheader("Latest session run")
    st.dataframe(table(st.session_state.results),hide_index=True)
