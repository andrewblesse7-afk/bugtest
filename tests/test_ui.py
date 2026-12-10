from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_testing_page(storage):
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    assert not app.exception
    assert "Sample" in app.dataframe[0].value["name"].tolist()
