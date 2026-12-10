from datetime import datetime, time, timedelta, timezone

import pandas as pd
import plotly.express as px
import streamlit as st

import reports
from demo import clear_demo_history, generate_demo_history
from presentation import result_table


def reset():
    for key in list(st.session_state):
        if key.startswith("history_"):
            del st.session_state[key]


st.title("History & Reports")
generate, clear = st.columns(2)
if generate.button("Generate Demo History"):
    generate_demo_history()
    reset()
    st.session_state.history_source = "Demo Data"
    st.success("Generated 10,000 synthetic checks for the past year.")
if clear.button("Clear Demo Data"):
    removed = clear_demo_history()
    st.success(f"Removed {removed:,} synthetic checks.")
source = st.selectbox("Data Source", ["All", "Real Data", "Demo Data"], key="history_source")
st.button("Reset Filters", on_click=reset)
search = st.text_input("Search by API name, URL or endpoint", key="history_search")
left, middle, right = st.columns(3)
date_range = left.selectbox("Date Range", ["All Time", "Last 24 Hours", "Last 7 Days", "Last 30 Days",
                                          "Last 12 Months", "Custom Date Range"], key="history_range")
now = datetime.now(timezone.utc)
start = end = None
days = {"Last 24 Hours": 1, "Last 7 Days": 7, "Last 30 Days": 30}
if date_range in days:
    start, end = now - timedelta(days=days[date_range]), now + timedelta(microseconds=1)
elif date_range == "Last 12 Months":
    start, end = now - pd.DateOffset(months=12), now + timedelta(microseconds=1)
elif date_range == "Custom Date Range":
    dates = left.date_input("Dates (inclusive, UTC)", (now.date(), now.date()), key="history_dates")
    if len(dates) != 2:
        st.info("Select both dates.")
        st.stop()
    start = datetime.combine(dates[0], time.min, timezone.utc)
    end = datetime.combine(dates[1] + timedelta(days=1), time.min, timezone.utc)
status = middle.selectbox("HTTP Status", ["All", "1xx", "2xx", "3xx", "4xx", "5xx", "Specific code",
                                         "No HTTP Response"], key="history_status")
if status == "Specific code":
    status = middle.number_input("HTTP code", 100, 599, 500, key="history_code")
failure = right.selectbox("Failure Type", ["All", "Client Error", "Server Error", "Timeout", "Connection Error",
                                          "Malformed JSON", "Slow Response", "Unexpected Status"], key="history_failure")
over = left.selectbox("Response Time", [None, 500, 1000, 2000, 5000],
                      format_func=lambda n: "All" if n is None else f"Over {n} ms", key="history_time")
sort = middle.selectbox("Sort by date", ["Newest first", "Oldest first"], key="history_sort")
oldest = sort == "Oldest first"
filters = dict(source=source, search=search, start=start.isoformat(timespec="microseconds") if start else None,
               end=end.isoformat(timespec="microseconds") if end else None, status=status,
               failure=failure, over=over)
signature = (source, search, date_range, st.session_state.get("history_dates"), status, failure, over, sort)
if st.session_state.get("history_signature") != signature:
    st.session_state.history_page = 1
    st.session_state.history_signature = signature
count = reports.count_results(filters)
st.write(f"Matching checks: {count}")
if not count:
    st.info("No checks match the selected filters.")
    st.stop()
pages = (count + 19) // 20
if st.session_state.get("history_page", 1) > pages:
    st.session_state.history_page = pages
page = st.number_input(f"Page (of {pages})", 1, pages, key="history_page")
st.dataframe(result_table(reports.fetch_results(filters, oldest, page)), hide_index=True)
if st.button("Prepare CSV"):
    st.download_button("Download all matching checks", reports.export_csv(filters, oldest),
                       "api-checks.csv", mime="text/csv", on_click="ignore")
st.subheader("Response Time Over Time")
trend = reports.trend_data(filters, count)
if trend:
    label = "Daily average (ms)" if count > 200 else "Response time (ms)"
    st.plotly_chart(px.line(trend, x="time", y="ms", markers=True, labels={"time": "Date and Time (UTC)", "ms": label}))
else:
    st.info("No HTTP responses in this selection.")
