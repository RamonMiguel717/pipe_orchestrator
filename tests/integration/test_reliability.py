"""Confiabilidade do engine (S2-05 a S2-10) com servidor real."""

from __future__ import annotations

import json
import time
from datetime import datetime

import httpx

from pipeorc.server.storage import repo
from pipeorc.server.storage.db import make_engine, make_session_factory
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait, wait_run

SLEEP = (
    "import time\ndef {name}():\n    print('{name} começou', flush=True)\n"
    "    time.sleep({secs})\n    return '{name}'\n"
)


def _ts(s: str | None) -> datetime:
    assert s is not None
    return datetime.fromisoformat(s.rstrip("Z"))


def _tasks(run: dict) -> dict:
    return {t["task_id"]: t for t in run["tasks"]}


def _wait_task_state(
    client: httpx.Client, run_id: str, task_id: str, state: str, timeout: float = 20
) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = client.get(f"/runs/{run_id}").json()
        if _tasks(run)[task_id]["state"] == state:
            return run
        time.sleep(0.1)
    raise AssertionError(f"{task_id} não chegou a {state}: {run}")


def _max_overlap(runs: list[dict]) -> int:
    events = []
    for r in runs:
        events.append((_ts(r["started_at"]), 1))
        events.append((_ts(r["finished_at"]), -1))
    events.sort(key=lambda e: (e[0], e[1]))
    cur = best = 0
    for _, delta in events:
        cur += delta
        best = max(best, cur)
    return best


# ------------------------------------------------------------------------------------------- S2-08
def test_cancel_running_run_kills_attempt_and_cancels_rest(client):
    ir = inline_pipeline(
        "longa",
        [
            ("a", "step", SLEEP.format(name="a", secs=30), {}),
            ("b", "step", "def b(x):\n    return x\n", {"inputs": {"x": "a"}}),
        ],
    )
    register_ir(client, ir)
    run_id = client.post("/runs", json={"pipeline": "longa"}).json()["id"]
    _wait_task_state(client, run_id, "a", "RUNNING")
    t0 = time.time()
    r = client.post(f"/runs/{run_id}:cancel")
    assert r.status_code == 202 and r.json()["result"] == "requested"
    run = wait_run(client, run_id, timeout=20)
    assert time.time() - t0 < 10, "a tentativa deveria ser interrompida, não esperar os 30 s"
    tk = _tasks(run)
    assert run["state"] == "CANCELLED" and run["error"] == "cancelado a pedido"
    assert tk["a"]["state"] == "CANCELLED" and tk["a"]["attempts"][0]["state"] == "CANCELLED"
    assert tk["b"]["state"] == "CANCELLED" and tk["b"]["attempts"] == []
    again = client.post(f"/runs/{run_id}:cancel")
    assert again.status_code == 409 and again.json()["error"]["code"] == "run_finished"
    assert client.post("/runs/inexistente:cancel").status_code == 404


def test_cancel_queued_run_and_per_pipeline_limit(client):
    register_ir(client, inline_pipeline("fila", [("a", "step", SLEEP.format(name="a", secs=2), {})]))
    first = client.post("/runs", json={"pipeline": "fila"}).json()["id"]
    second = client.post("/runs", json={"pipeline": "fila"}).json()["id"]
    _wait_task_state(client, first, "a", "RUNNING")
    assert client.get(f"/runs/{second}").json()["state"] == "PENDING"  # limite padrão: 1 por pipeline
    r = client.post(f"/runs/{second}:cancel")
    assert r.status_code == 202 and r.json() == {
        "run_id": second,
        "result": "cancelled",
        "state": "CANCELLED",
    }
    assert wait_run(client, first)["state"] == "SUCCESS"
    assert _tasks(client.get(f"/runs/{second}").json())["a"]["state"] == "CANCELLED"


def test_per_pipeline_limit_serializes_then_allows_overlap(client):
    register_ir(client, inline_pipeline("lim", [("a", "step", SLEEP.format(name="a", secs=1), {})]))
    ids = [client.post("/runs", json={"pipeline": "lim"}).json()["id"] for _ in range(2)]
    runs = [wait_run(client, i) for i in ids]
    assert _max_overlap(runs) == 1
    assert _ts(runs[1]["started_at"]) >= _ts(runs[0]["finished_at"])

    patched = client.patch("/pipelines/lim", json={"max_parallel_runs": 2})
    assert patched.status_code == 200 and patched.json()["max_parallel_runs"] == 2
    ids = [client.post("/runs", json={"pipeline": "lim"}).json()["id"] for _ in range(2)]
    runs = [wait_run(client, i) for i in ids]
    assert _max_overlap(runs) == 2
    assert client.patch("/pipelines/lim", json={"max_parallel_runs": 0}).status_code == 422


# ------------------------------------------------------------------------------------------- S2-09
def test_global_concurrency_limit_under_load(server_factory):
    server = server_factory(max_parallel_runs=3)
    with server.client() as client:
        register_ir(client, inline_pipeline("carga", [("a", "step", SLEEP.format(name="a", secs=0.5), {})]))
        client.patch("/pipelines/carga", json={"max_parallel_runs": 20})
        ids = [client.post("/runs", json={"pipeline": "carga"}).json()["id"] for _ in range(20)]
        runs = [wait_run(client, i, timeout=120) for i in ids]
    assert all(r["state"] == "SUCCESS" for r in runs)
    overlap = _max_overlap(runs)
    assert 2 <= overlap <= 3, overlap


# ------------------------------------------------------------------------------------------- S2-07
def test_task_timeout_fails_and_skips_dependents(client):
    ir = inline_pipeline(
        "tempo",
        [
            ("lento", "step", SLEEP.format(name="lento", secs=20), {"timeout_s": 1}),
            ("depois", "step", "def depois(x):\n    return x\n", {"inputs": {"x": "lento"}}),
        ],
    )
    register_ir(client, ir)
    t0 = time.time()
    run = run_and_wait(client, "tempo")
    assert time.time() - t0 < 12
    tk = _tasks(run)
    assert tk["lento"]["state"] == "FAILED" and "tempo limite de 1s" in tk["lento"]["error"]
    assert tk["depois"]["state"] == "SKIPPED"


def test_run_timeout_from_configuration(server_factory):
    server = server_factory(run_timeout_s=2)
    with server.client() as client:
        ir = inline_pipeline(
            "run_lento",
            [
                ("a", "step", SLEEP.format(name="a", secs=30), {}),
                ("rapido", "step", "def rapido():\n    return 1\n", {}),
                ("c", "step", "def c(x):\n    return x\n", {"inputs": {"x": "a"}}),
            ],
        )
        register_ir(client, ir)
        t0 = time.time()
        run = run_and_wait(client, "run_lento", timeout=30)
    assert time.time() - t0 < 12
    tk = _tasks(run)
    assert run["state"] == "FAILED" and "tempo limite do run (2s)" in run["error"]
    assert tk["a"]["state"] == "FAILED" and "tempo limite do run" in tk["a"]["error"]
    assert tk["rapido"]["state"] == "SUCCESS"
    assert tk["c"]["state"] in ("SKIPPED",)


# ------------------------------------------------------------------------------------------- S2-06
def test_retries_with_exponential_backoff_and_retry_wait(live_server, client):
    source = (
        "import os, pathlib\ndef instavel():\n"
        "    marker = pathlib.Path(os.environ['PIPEORC_WORKDIR']).parent / 'n.txt'\n"
        "    n = int(marker.read_text()) if marker.exists() else 0\n"
        "    marker.write_text(str(n + 1))\n"
        "    if n < 2:\n        raise RuntimeError(f'falha {n}')\n"
        "    return n\n"
    )
    register_ir(client, inline_pipeline("retry2", [("instavel", "step", source, {"retries": 3})]))
    run = run_and_wait(client, "retry2")
    att = _tasks(run)["instavel"]["attempts"]
    assert [a["state"] for a in att] == ["FAILED", "FAILED", "SUCCESS"]
    gap1 = (_ts(att[1]["started_at"]) - _ts(att[0]["finished_at"])).total_seconds()
    gap2 = (_ts(att[2]["started_at"]) - _ts(att[1]["finished_at"])).total_seconds()
    assert gap1 >= 0.2 and gap2 >= 0.4 and gap2 > gap1  # base 0,2 s nos testes; dobra a cada tentativa

    seen = []
    with httpx.stream(
        "GET",
        live_server.base_url + "/api/v1/events",
        params={"run": run["id"]},
        headers={"Authorization": f"Bearer {live_server.token}", "Last-Event-ID": "0"},
        timeout=httpx.Timeout(10, read=10),
    ) as resp:
        for line in resp.iter_lines():
            if line.startswith("data: "):
                payload = json.loads(line[6:])
                seen.append((payload["kind"], payload.get("state"), payload.get("error")))
                if payload["kind"] == "run.state" and payload.get("state") == "SUCCESS":
                    break
    task_events = [(state, error) for kind, state, error in seen if kind == "task.state"]
    assert any(state == "RETRY_WAIT" and error for state, error in task_events)
    # a nova tentativa entra na fila sem o erro da anterior (que fica guardado na própria tentativa)
    assert [error for state, error in task_events if state == "QUEUED"] == [None, None, None]


# ------------------------------------------------------------------------------------------- S2-10
def test_recovery_after_restart(server_factory, home):
    first = server_factory()
    with first.client() as client:
        register_ir(client, inline_pipeline("queda", [("a", "step", SLEEP.format(name="a", secs=30), {})]))
        register_ir(client, inline_pipeline("rapida", [("a", "step", "def a():\n    return 1\n", {})]))
        orphan = client.post("/runs", json={"pipeline": "queda"}).json()["id"]
        _wait_task_state(client, orphan, "a", "RUNNING")
    server_factory.stop(first)

    # enquanto o servidor está fora: um run na fila (PENDING) e um run "RUNNING" deixado por uma queda
    engine = make_engine(first.settings.db_url)
    with make_session_factory(engine)() as s:
        project = repo.default_project(s)
        pipe = repo.get_pipeline(s, project.id, "rapida")
        queued = repo.create_run(s, pipe, repo.latest_version(pipe), {}, trigger="api").id
        crashed_run = repo.create_run(s, pipe, repo.latest_version(pipe), {}, trigger="api")
        crashed_run.state = "RUNNING"
        crashed_run.task_runs[0].state = "RUNNING"
        crashed = crashed_run.id
        s.commit()
    engine.dispose()

    second = server_factory()
    with second.client() as client:
        stopped = client.get(f"/runs/{orphan}").json()  # encerramento normal: registrado na hora
        assert stopped["state"] == "FAILED" and "encerrado" in stopped["error"]
        assert _tasks(stopped)["a"]["state"] == "FAILED"
        lost = client.get(f"/runs/{crashed}").json()  # queda: corrigido na partida seguinte
        assert lost["state"] == "FAILED" and "reiniciado" in lost["error"]
        assert _tasks(lost)["a"]["state"] == "FAILED"
        assert wait_run(client, queued)["state"] == "SUCCESS"  # reenviado na partida
