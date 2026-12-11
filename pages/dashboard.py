import json
import streamlit as st
import pandas as pd
import plotly.express as px
import database
from display import table

st.title("Dashboard")
st.caption("Saved real checks for active APIs. Dates use UTC.")
with database.connection() as db:
    latest = [dict(r) for r in db.execute("""SELECT r.* FROM apis a LEFT JOIN results r ON r.id=(
        SELECT id FROM results WHERE api_id=a.id AND is_demo=0 ORDER BY checked_at DESC,id DESC LIMIT 1)
        WHERE a.is_active=1""")]
    recent = [dict(r) for r in db.execute("""SELECT r.* FROM results r JOIN apis a ON a.id=r.api_id
        WHERE a.is_active=1 AND r.is_demo=0 ORDER BY checked_at DESC,r.id DESC LIMIT 20""")]
    daily = [dict(r) for r in db.execute("""SELECT substr(checked_at,1,10) AS date,
        avg(response_time_ms) AS milliseconds FROM results r JOIN apis a ON a.id=r.api_id
        WHERE a.is_active=1 AND is_demo=0 AND actual_status IS NOT NULL GROUP BY date ORDER BY date""")]
checked = [r for r in latest if r["id"] is not None]
healthy = sum(r["success"] for r in checked)
times = [r["response_time_ms"] for r in checked if r["actual_status"] is not None]
cols = st.columns(5)
for col,label,value in zip(cols,["Total APIs","Healthy APIs","APIs with Problems","Never Checked","Average Response Time"],
    [len(latest),healthy,len(checked)-healthy,len(latest)-len(checked),
     f"{sum(times)/len(times):.1f} ms" if times else "—"]):
    col.metric(label,value)
if not checked:
    st.info("Run an API check to populate the dashboard.")
else:
    if daily:
        st.subheader("Response Time Trend")
        st.plotly_chart(px.line(daily,x="date",y="milliseconds"))
    st.subheader("Latest Check Outcomes")
    st.plotly_chart(px.pie(names=["Passed","Failed"],values=[healthy,len(checked)-healthy]))
    labels = [p for r in checked for p in json.loads(r["failure_types"])]
    if labels:
        st.subheader("Failure Distribution")
        counts = pd.Series(labels).value_counts()
        st.bar_chart(counts)
    st.subheader("Latest Checks")
    st.dataframe(table(recent),hide_index=True)
    st.subheader("Endpoints Needing Attention")
    problems = [r for r in checked if not r["success"]]
    if problems:
        st.dataframe(table(problems),hide_index=True)
    else:
        st.write("All checked APIs passed their latest check.")
