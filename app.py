import streamlit as st

import database

st.set_page_config(page_title="API Failure Detection and Analysis", layout="wide")
database.initialize()
st.navigation([st.Page("pages/dashboard.py", title="Dashboard"),
               st.Page("pages/api_testing.py", title="API Testing"),
               st.Page("pages/history_reports.py", title="History & Reports")]).run()
