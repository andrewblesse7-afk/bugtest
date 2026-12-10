from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_testing_page(storage):
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    assert app.metric[3].value == "1"
    app.switch_page("pages/api_testing.py").run()
    assert not app.exception
    assert "Sample" in app.dataframe[0].value["name"].tolist()


def test_external_url_edit_does_not_reuse_token(storage, monkeypatch):
    import database
    import api_checker

    seen = []

    async def record(apis, tokens):
        seen.append(tokens[storage["id"]])
        return []

    monkeypatch.setattr(api_checker, "check_many", record)
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.switch_page("pages/api_testing.py").run()
    app.session_state["tokens"] = {(storage["id"], storage["url"]): "example"}
    database.save_api(dict(storage, url="https://different.example/"), storage["id"])
    app.run()
    next(b for b in app.button if b.label == "Test API").click().run()
    assert not app.exception and seen == [""]
