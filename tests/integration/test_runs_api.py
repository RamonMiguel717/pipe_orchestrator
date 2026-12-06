"""S0-23 — rotas de runs: criar, listar com filtros e cursor, obter, tarefas, logs."""

from __future__ import annotations

from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait, wait_run

QUICK = [("a", "step", "def a():\n    print('oi')\n    return 1\n", {})]


def test_create_get_tasks_and_logs(client):
    register_ir(client, inline_pipeline("rapida", QUICK))
    r = client.post("/runs", json={"pipeline": "rapida"})
    assert r.status_code == 202
    created = r.json()
    assert created["state"] in {"PENDING", "RUNNING"} and created["trigger"] == "api"
    assert [t["task_id"] for t in created["tasks"]] == ["a"] and created["tasks"][0]["state"] == "PENDING"

    done = wait_run(client, created["id"])
    assert done["state"] == "SUCCESS" and done["started_at"] and done["finished_at"]

    tasks = client.get(f"/runs/{created['id']}/tasks").json()
    assert tasks[0]["state"] == "SUCCESS" and tasks[0]["attempts"][0]["exit_code"] == 0
    assert tasks[0]["attempts"][0]["has_outputs"] is True

    logs = client.get(f"/runs/{created['id']}/tasks/a/attempts/1/logs")
    assert logs.status_code == 200 and "oi" in logs.text
    tail = client.get(f"/runs/{created['id']}/tasks/a/attempts/1/logs", params={"tail": 1})
    assert "oi" in tail.text and len(tail.text.splitlines()) == 1

    assert client.get(f"/runs/{created['id']}/tasks/zz/attempts/1/logs").status_code == 404
    assert client.get(f"/runs/{created['id']}/tasks/a/attempts/7/logs").status_code == 404
    assert client.get("/runs/inexistente").status_code == 404


def test_list_runs_with_filters_and_cursor(client):
    register_ir(client, inline_pipeline("p1", QUICK))
    register_ir(client, inline_pipeline("p2", QUICK))
    ids = []
    for name in ("p1", "p2", "p1", "p1", "p2"):
        ids.append(run_and_wait(client, name)["id"])

    page = client.get("/runs", params={"limit": 2}).json()
    assert len(page["items"]) == 2 and page["next_cursor"]
    page2 = client.get("/runs", params={"limit": 2, "after": page["next_cursor"]}).json()
    assert len(page2["items"]) == 2 and page2["next_cursor"]
    page3 = client.get("/runs", params={"limit": 2, "after": page2["next_cursor"]}).json()
    assert len(page3["items"]) == 1 and page3["next_cursor"] is None
    seen = [r["id"] for r in page["items"] + page2["items"] + page3["items"]]
    assert sorted(seen) == sorted(ids) and len(set(seen)) == 5

    only_p1 = client.get("/runs", params={"pipeline": "p1"}).json()["items"]
    assert len(only_p1) == 3 and all(r["pipeline_name"] == "p1" for r in only_p1)
    assert len(client.get("/runs", params={"state": "SUCCESS"}).json()["items"]) == 5
    assert client.get("/runs", params={"state": "FAILED"}).json()["items"] == []
    assert client.get("/runs", params={"pipeline": "nao_existe"}).status_code == 404


def test_run_unknown_pipeline_and_version(client):
    register_ir(client, inline_pipeline("p", QUICK))
    assert client.post("/runs", json={"pipeline": "zzz"}).status_code == 404
    assert client.post("/runs", json={"pipeline": "p", "version": 3}).status_code == 404


def test_run_with_unconfigured_executor_rejected(live_server, client):
    """Executor que o servidor não tem (ex.: plugin ausente) recusa o run na criação.

    Desde a Sprint 1 o Docker é configurado sempre; parado, o run é aceito e falha antes de começar (S1-11).
    """
    executors = live_server.server.config.app.state.pipeorc.run_manager.executors
    docker_executor = executors.pop("docker")
    try:
        ir = inline_pipeline(
            "docker",
            [("a", "step", "def a(): pass", {"executor": {"kind": "docker", "image": "python:3.12-slim"}})],
        )
        register_ir(client, ir)
        r = client.post("/runs", json={"pipeline": "docker"})
        assert r.status_code == 409 and r.json()["error"]["code"] == "executor_unavailable"
        assert r.json()["error"]["message"] == "Executor 'docker' indisponível: não configurado"
    finally:
        executors["docker"] = docker_executor


def test_run_trigger_manual_or_api(client):
    register_ir(client, inline_pipeline("gat", QUICK))
    manual = client.post("/runs", json={"pipeline": "gat", "trigger": "manual"}).json()
    assert manual["trigger"] == "manual"
    assert client.post("/runs", json={"pipeline": "gat"}).json()["trigger"] == "api"
    assert client.post("/runs", json={"pipeline": "gat", "trigger": "schedule"}).status_code == 422
    page = client.get("/runs", params={"pipeline": "gat"}).json()
    assert {r["trigger"] for r in page["items"]} == {"manual", "api"}
