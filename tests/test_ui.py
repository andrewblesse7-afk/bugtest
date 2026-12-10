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


def test_edit_form_requires_new_token_for_new_url(storage):
    import database

    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.switch_page("pages/api_testing.py").run()
    old_key = (storage["id"], storage["url"])
    app.session_state["tokens"] = {old_key: "example"}
    next(b for b in app.button if b.label == "Edit API").click().run()
    assert next(w for w in app.text_input if w.label.startswith("Access Token")).value == ""
    new_url = "https://new.example/path"
    next(w for w in app.text_input if w.label == "API URL").set_value(new_url)
    next(b for b in app.button if b.label == "Save API").click().run()
    assert database.list_apis()[0]["url"] == new_url
    assert old_key not in app.session_state["tokens"]
    assert app.session_state["tokens"][(storage["id"], new_url)] == ""
