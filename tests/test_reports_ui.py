import io
from pathlib import Path
import pandas as pd
from streamlit.testing.v1 import AppTest
import database
from demo import generate_history
from display import csv_bytes

ROOT = Path(__file__).resolve().parents[1]


def test_demo_filters_export_and_reset(tmp_path,monkeypatch):
    monkeypatch.setenv("API_MONITOR_DB",str(tmp_path/"checks.db"))
    database.initialize()
    generate_history()
    filters = dict(source="Demo Data", search="/success",status="5xx",
                   failure="Slow Response",over=2000,start="2000",end="2100")
    count = database.count(filters)
    assert count>20
    rows = database.history(filters)
    assert all(r["is_demo"] and r["actual_status"]>=500 for r in rows)
    exported = pd.read_csv(io.BytesIO(csv_bytes(rows)))
    assert len(exported)==count and set(exported["Data Source"])=={"Demo Data"}
    assert database.count({"source":"Real Data"})==0
    assert len(database.history({"source":"Demo Data"},page=500))==20
    assert database.history({"source":"Demo Data"},page=501)==[]
    app = AppTest.from_file(str(ROOT/"app.py")).run()
    app.switch_page("pages/history.py").run()
    assert not app.exception and len(app.dataframe[0].value)==20
    next(s for s in app.selectbox if s.label=="Data Source").select("Real Data").run()
    assert not app.exception and not app.dataframe
    next(b for b in app.button if b.label=="Reset Filters").click().run()
    assert not app.exception and len(app.dataframe[0].value)==20
