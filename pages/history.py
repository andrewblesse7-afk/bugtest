from datetime import datetime, timedelta, timezone, time
import pandas as pd
import streamlit as st
import plotly.express as px
import database
from demo import generate_history
from display import table, csv_bytes


def reset():
    for key in list(st.session_state):
        if key.startswith("history_"):
            del st.session_state[key]


st.title("History & Reports")
if st.button("Generate Demo History"):
    generate_history()
    reset()
    st.session_state.history_source="Demo Data"
    st.success("Generated 10,000 synthetic checks.")
if st.button("Clear Demo Data"):
    database.clear_demo()
    st.success("Synthetic history cleared.")
st.button("Reset Filters",on_click=reset)
source = st.selectbox("Data Source",["All","Real Data","Demo Data"],key="history_source")
search = st.text_input("Search by name, URL or endpoint",key="history_search")
period = st.selectbox("Date Range",["All Time","Last 24 Hours","Last 7 Days","Last 30 Days",
    "Last 12 Months","Custom Date Range"],key="history_period")
now = datetime.now(timezone.utc)
start = end = None
days = {"Last 24 Hours":1,"Last 7 Days":7,"Last 30 Days":30}
if period in days:
    start = now-timedelta(days=days[period])
elif period=="Last 12 Months":
    start = now-pd.DateOffset(months=12)
elif period=="Custom Date Range":
    dates = st.date_input("Dates (inclusive, UTC)",(now.date(),now.date()),key="history_dates")
    if len(dates)!=2:
        st.info("Select two dates.")
        st.stop()
    start = datetime.combine(dates[0],time.min,timezone.utc)
    end = datetime.combine(dates[1]+timedelta(days=1),time.min,timezone.utc)
status = st.selectbox("HTTP Status",["All","1xx","2xx","3xx","4xx","5xx","Specific code","No HTTP Response"],
                      key="history_status")
if status=="Specific code":
    status = st.number_input("Code",100,599,200,key="history_code")
failure = st.selectbox("Failure Type",["All","Unexpected HTTP Status","Client Error","Server Error",
    "Timeout","Connection Error","Malformed JSON","Slow Response"],key="history_failure")
over = st.selectbox("Response Time",[None,500,1000,2000,5000],
    format_func=lambda n:"All" if n is None else f"Over {n} ms",key="history_over")
order = st.selectbox("Sort by date",["Newest first","Oldest first"],key="history_order")
filters = dict(search=search,source=source,status=status,failure=failure,over=over,
    start=start.isoformat() if start else None,end=end.isoformat() if end else None)
signature = (source,search,period,str(st.session_state.get("history_dates")),status,failure,over,order)
if st.session_state.get("history_signature")!=signature:
    st.session_state.history_page=1
    st.session_state.history_signature=signature
count = database.count(filters)
st.write(f"Matching results: {count:,}")
if count:
    pages = (count+19)//20
    st.session_state.history_page=min(st.session_state.get("history_page",1),pages)
    page = st.number_input(f"Page of {pages}",1,pages,key="history_page")
    oldest = order=="Oldest first"
    st.dataframe(table(database.history(filters,page,oldest)),hide_index=True)
    if st.button("Prepare CSV"):
        st.download_button("Download all matching results",csv_bytes(database.history(filters,oldest=oldest)),
                           "checks.csv","text/csv",on_click="ignore")
    trend = database.trend(filters)
    if trend:
        st.subheader("Daily Average Response Time")
        st.plotly_chart(px.line(trend,x="date",y="milliseconds"))
else:
    st.info("No matching checks.")
