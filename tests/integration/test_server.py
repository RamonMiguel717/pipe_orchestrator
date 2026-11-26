"""S0-19 / S0-20 / S0-25 — servidor: health sem token, 401 no formato único, OpenAPI, formato de erro."""

from __future__ import annotations

import httpx

from tests.integration.conftest import inline_pipeline, register_ir


def test_health_without_token_and_401_elsewhere(live_server):
    r = httpx.get(live_server.base_url + "/api/v1/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    with live_server.client(token=None) as anon:
        r = anon.get("/pipelines")
        assert r.status_code == 401
        body = r.json()
        assert body["error"]["code"] == "unauthorized" and "Bearer" in body["error"]["message"]
    with live_server.client(token="po_errado") as wrong:
        assert wrong.get("/pipelines").status_code == 401
    assert live_server.settings.host == "127.0.0.1"


def test_openapi_lists_every_route(client, live_server):
    spec = httpx.get(live_server.base_url + "/api/openapi.json").json()
    paths = set(spec["paths"])
    expected = {
        "/api/v1/health",
        "/api/v1/info",
        "/api/v1/pipelines:register",
        "/api/v1/pipelines",
        "/api/v1/pipelines/{ref}",
        "/api/v1/pipelines/{ref}/versions",
        "/api/v1/pipelines/{ref}/versions/{number}",
        "/api/v1/pipelines/{ref}/export",
        "/api/v1/runs",
        "/api/v1/runs/{run_id}",
        "/api/v1/runs/{run_id}/tasks",
        "/api/v1/runs/{run_id}/tasks/{task_id}/attempts/{number}/logs",
        "/api/v1/runs/{run_id}/tasks/{task_id}/attempts/{number}/logs/stream",
        "/api/v1/runs/{run_id}/events",
        "/api/v1/events",
        "/api/v1/ir/schema",
    }
    missing = expected - paths
    assert not missing, missing
    assert spec["openapi"].startswith("3.1")
    assert httpx.get(live_server.base_url + "/api/docs").status_code == 200


def test_error_format_and_messages(client):
    r = client.get("/pipelines/nao_existe")
    assert r.status_code == 404
    assert r.json() == {
        "error": {"code": "not_found", "message": "Pipeline 'nao_existe' não encontrada.", "details": []}
    }

    ir = inline_pipeline("quebrada", [("a", "step", "def a(): pass", {})])
    ir["tasks"][0]["type"] = "extrair"
    r = client.post("/pipelines:register", json=ir)
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "ir_invalid" and body["details"]
    assert any("type" in d["field"] for d in body["details"])

    r = client.post("/runs", json={"pipeline": 123})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"

    r = client.get("/runs", params={"after": "inexistente"})
    assert r.status_code == 422 and "Cursor" in r.json()["error"]["message"]


def test_info_lists_executors(client, live_server):
    r = client.get("/info")
    assert r.status_code == 200
    data = r.json()
    kinds = {e["kind"]: e for e in data["executors"]}
    assert kinds["local"]["status"] == "ready"
    assert kinds["docker"]["status"] in {"ready", "not_running", "not_installed", "unknown"}
    assert data["data_dir"] == str(live_server.home.resolve())


def test_ir_schema_endpoint(client):
    r = client.get("/ir/schema")
    assert r.status_code == 200 and r.json()["$id"] == "pipeorc/ir/0.1"


def test_register_then_root_without_ui(client, live_server):
    register_ir(client, inline_pipeline("p", [("a", "step", "def a(): return 1", {})]))
    r = httpx.get(live_server.base_url + "/")
    assert r.status_code == 200


def test_spa_serving_and_path_safety(live_server):
    from pipeorc.server.main import STATIC_DIR

    base = live_server.base_url
    assert httpx.get(base + "/api/nao_existe").status_code == 404
    if not (STATIC_DIR / "index.html").exists():
        assert httpx.get(base + "/").json()["ui"].startswith("interface não compilada")
        return
    root = httpx.get(base + "/")
    assert root.status_code == 200 and '<div id="root">' in root.text
    deep = httpx.get(base + "/runs/abc123")  # rota do cliente: devolve o index
    assert deep.status_code == 200 and deep.text == root.text
    assert httpx.get(base + "/assets/nao_existe.js").status_code == 404
    escape = httpx.get(base + "/..%2F..%2Fpyproject.toml")
    assert "[project]" not in escape.text
