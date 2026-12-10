import plotly.express as px
import streamlit as st

from database import dashboard_data
from presentation import problem_text, result_table

st.title("Dashboard")
st.caption("Based on saved checks for active APIs. Times are shown in UTC.")
endpoints, latest, trend = dashboard_data()
problems = [r for r in endpoints if r["success"] == 0]
unchecked = sum(r["success"] is None for r in endpoints)
times = [r["response_time_ms"] for r in endpoints if r["actual_status"] is not None]
metrics = st.columns(5)
metrics[0].metric("Total APIs", len(endpoints))
metrics[1].metric("Healthy APIs", sum(r["success"] == 1 for r in endpoints))
metrics[2].metric("APIs with Problems", len(problems))
metrics[3].metric("Never Checked", unchecked)
average = f"{sum(times) / len(times):,.1f} ms" if times else "—"
metrics[4].metric("Average Response Time", average, help="Mean of the latest checks that received a response.")
if not latest:
    st.info("No checks saved for active APIs. Run a check on the API Testing page.")
else:
    st.subheader("Response Time Trend")
    if trend:
        st.plotly_chart(px.line(trend, x="day", y="ms", markers=True,
                            labels={"day": "Date (UTC)", "ms": "Daily average (ms)"}))
    else:
        st.info("No HTTP responses received yet.")
    st.subheader("Latest Checks")
    st.dataframe(result_table(latest), hide_index=True)
    st.subheader("Endpoints Needing Attention")
    if problems:
        st.dataframe([{"API Name": r["name"], "URL": r["url"], "Failure Type": problem_text(r["failure_type"])}
                      for r in problems], hide_index=True)
    else:
        st.write("No failures in the latest checks.")
