import database
from demo import load_demo_apis
from test_api import app


def test_load_is_repeatable_and_covers_local_routes(storage):
    endpoints = load_demo_apis()
    routes = {(m, r.path) for r in app.routes if r.path not in
              ("/docs", "/openapi.json", "/redoc", "/docs/oauth2-redirect") for m in r.methods}
    assert {(a["method"], a["url"].split("8765")[1]) for a in endpoints} == routes
    database.archive_api(endpoints[0]["id"])
    assert load_demo_apis() == endpoints
    assert len(database.list_apis()) == len(routes) + 1
