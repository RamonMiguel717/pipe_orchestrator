"""S4-11 — webhook de entrada (`POST /api/v1/hooks/{pipeline}/{token}`) e gatilho "ao concluir outra
pipeline" (sucesso ou qualquer término), com ciclo recusado (DoR-13)."""

from __future__ import annotations

import time

import httpx

from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait, wait_run

OK = "def a():\n    return 1\n"
FAIL = "def a():\n    raise RuntimeError('x')\n"
ECHO = "def a(dia='ontem'):\n    print('dia', dia)\n    return dia\n"


def _register(client, name: str, source: str = OK, **meta) -> None:
    register_ir(client, inline_pipeline(name, [("a", "step", source, {})], **meta))


def _runs(client, pipeline: str) -> list[dict]:
    return client.get("/runs", params={"pipeline": pipeline}).json()["items"]


def _wait_runs(client, pipeline: str, count: int, timeout: float = 20) -> list[dict]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        items = _runs(client, pipeline)
        if len(items) >= count:
            return items
        time.sleep(0.1)
    return _runs(client, pipeline)


def test_webhook_starts_a_run_with_body_params(live_server, client):
    ir = inline_pipeline(
        "eco", [("a", "step", ECHO, {"params": {"dia": "${param:dia}"}})], params={"dia": "ontem"}
    )
    register_ir(client, ir)
    r = client.post("/pipelines/eco/triggers", json={"kind": "webhook"})
    assert r.status_code == 201, r.text
    created = r.json()
    token = created["token"]
    assert token.startswith("ph_") and len(token) > 40
    assert created["path"] == "/api/v1/hooks/eco/***"
    listed = client.get("/pipelines/eco/triggers").json()
    assert listed[0]["token"] is None, "o token só aparece na criação"

    url = f"{live_server.base_url}/api/v1/hooks/eco/{token}"
    r = httpx.post(url, json={"dia": "hoje"})  # sem Bearer: o token do caminho é a credencial
    assert r.status_code == 202, r.text
    run = wait_run(client, r.json()["run_id"])
    assert run["state"] == "SUCCESS" and run["trigger"] == "webhook" and run["params"] == {"dia": "hoje"}

    assert httpx.post(url, content=b"").status_code == 202  # corpo vazio: parâmetros padrão
    assert httpx.post(f"{live_server.base_url}/api/v1/hooks/eco/ph_errado", json={}).status_code == 404
    assert httpx.post(url, json=[1, 2]).status_code == 422
    r = httpx.post(url, json={"cidade": "x"})
    assert r.status_code == 422 and "cidade" in r.json()["error"]["message"]
    assert httpx.post(url, content=b'{"dia": "' + b"x" * 70000 + b'"}').status_code == 413

    _register(client, "outra")
    assert httpx.post(f"{live_server.base_url}/api/v1/hooks/outra/{token}", json={}).status_code == 404
    assert client.delete(f"/pipelines/eco/triggers/{created['id']}").status_code == 204
    assert httpx.post(url, json={}).status_code == 404


def test_after_pipeline_on_success_and_on_any(client):
    _register(client, "origem")
    _register(client, "origem_falha", FAIL)
    _register(client, "depois")
    _register(client, "depois_qualquer")
    r = client.post("/pipelines/depois/triggers", json={"kind": "after_pipeline", "upstream": "origem"})
    assert r.status_code == 201 and r.json()["upstream"] == "origem" and r.json()["on"] == "success"
    client.post("/pipelines/depois/triggers", json={"kind": "after_pipeline", "upstream": "origem_falha"})
    client.post(
        "/pipelines/depois_qualquer/triggers",
        json={"kind": "after_pipeline", "upstream": "origem_falha", "on": "any"},
    )

    upstream = run_and_wait(client, "origem")
    (chained,) = _wait_runs(client, "depois", 1)
    chained = wait_run(client, chained["id"])
    assert chained["trigger"] == "pipeline" and chained["parent_run_id"] == upstream["id"]
    assert chained["state"] == "SUCCESS"

    failed = run_and_wait(client, "origem_falha")
    assert failed["state"] == "FAILED"
    (anyway,) = _wait_runs(client, "depois_qualquer", 1)
    assert anyway["parent_run_id"] == failed["id"]
    time.sleep(1)
    assert len(_runs(client, "depois")) == 1, "on=success não dispara depois de uma falha"


def test_cycles_duplicates_and_cleanup(client):
    for name in ("a", "b", "c"):
        _register(client, name)
    assert (
        client.post("/pipelines/b/triggers", json={"kind": "after_pipeline", "upstream": "a"}).status_code
        == 201
    )
    assert (
        client.post("/pipelines/c/triggers", json={"kind": "after_pipeline", "upstream": "b"}).status_code
        == 201
    )
    r = client.post("/pipelines/a/triggers", json={"kind": "after_pipeline", "upstream": "c"})
    assert r.status_code == 409
    assert r.json()["error"]["message"] == (
        "esse encadeamento fecha um ciclo: c → a → b → c. Remova uma das ligações."
    )
    r = client.post("/pipelines/a/triggers", json={"kind": "after_pipeline", "upstream": "a"})
    assert r.status_code == 409 and "a → a" in r.json()["error"]["message"]
    r = client.post("/pipelines/b/triggers", json={"kind": "after_pipeline", "upstream": "a"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "trigger_exists"
    r = client.post("/pipelines/b/triggers", json={"kind": "after_pipeline"})
    assert r.status_code == 422
    assert client.delete("/pipelines/a").status_code == 204
    assert client.get("/pipelines/b/triggers").json() == [], (
        "gatilho que esperava pela pipeline apagada sai junto"
    )
