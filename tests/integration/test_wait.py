"""S4-09 — `wait`: verificação periódica até devolver verdadeiro, numa tentativa só (DoR-2, DoR-3)."""

from __future__ import annotations

import time
from datetime import datetime

from tests.integration.conftest import TERMINAL, inline_pipeline, register_ir, run_and_wait, wait_run

# conta as verificações num arquivo da pasta da tentativa (cada verificação roda na mesma pasta)
COUNTER = """import pathlib
def esperar():
    f = pathlib.Path('n.txt')
    n = int(f.read_text()) + 1 if f.exists() else 1
    f.write_text(str(n))
    print('verificando', n)
    {body}
"""


def _tasks(run: dict) -> dict:
    return {t["task_id"]: t for t in run["tasks"]}


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.rstrip("Z"))


def _wait_pipeline(name: str, body: str, wait: dict, **opts) -> dict:
    return inline_pipeline(
        name,
        [
            ("esperar", "wait", COUNTER.format(body=body), {"wait": wait, **opts}),
            ("seguir", "load", "def seguir(v):\n    return v\n", {"inputs": {"v": "esperar"}}),
        ],
    )


def test_checks_until_true_in_a_single_attempt(client, live_server):
    register_ir(client, _wait_pipeline("espera_ok", "return n >= 3", {"interval_s": 1, "max_wait_s": 30}))
    run = run_and_wait(client, "espera_ok")
    tk = _tasks(run)
    assert run["state"] == "SUCCESS", run
    attempts = tk["esperar"]["attempts"]
    assert len(attempts) == 1 and attempts[0]["checks"] == 3
    assert tk["seguir"]["state"] == "SUCCESS"
    log = (live_server.settings.runs_dir / run["id"] / "esperar" / "attempt-1" / "log.txt").read_text("utf-8")
    assert "— verificação 1 às" in log and "— verificação 3 às" in log
    assert log.count("verificando") == 3


def test_max_wait_fails_without_new_attempts(client):
    register_ir(
        client,
        _wait_pipeline("espera_estoura", "return False", {"interval_s": 1, "max_wait_s": 2}, retries=2),
    )
    run = run_and_wait(client, "espera_estoura")
    tk = _tasks(run)
    assert run["state"] == "FAILED"
    assert tk["esperar"]["state"] == "FAILED"
    assert len(tk["esperar"]["attempts"]) == 1, "estourar o max_wait não cria tentativas novas"
    err = tk["esperar"]["error"]
    assert err.startswith("a condição não foi atendida em 2 s;"), err
    assert tk["seguir"]["state"] == "SKIPPED"


def test_exception_uses_retries_and_max_wait_keeps_counting(client):
    # a pasta do passo (..) é a mesma nas duas tentativas: só a primeira falha
    body = (
        "marca = pathlib.Path('..') / 'falhou'\n"
        "    if not marca.exists():\n"
        "        marca.write_text('1')\n"
        "        raise RuntimeError('ainda não')\n"
        "    return n >= 3"
    )
    register_ir(client, _wait_pipeline("espera_erro", body, {"interval_s": 1, "max_wait_s": 30}, retries=1))
    run = run_and_wait(client, "espera_erro")
    tk = _tasks(run)
    assert run["state"] == "SUCCESS", run
    a1, a2 = tk["esperar"]["attempts"]
    assert a1["state"] == "FAILED" and a1["checks"] == 1
    # a segunda tentativa tem pasta nova: o contador recomeça
    assert a2["state"] == "SUCCESS" and a2["checks"] == 3


def test_waiting_state_shows_next_check_and_frees_the_slot(server_factory):
    handle = server_factory(max_parallel_tasks=1)
    with handle.client() as client:
        ir = inline_pipeline(
            "espera_vaga",
            [
                (
                    "esperar",
                    "wait",
                    COUNTER.format(body="return n >= 3"),
                    {"wait": {"interval_s": 2, "max_wait_s": 30}},
                ),
                ("outro", "step", "import time\ndef outro():\n    time.sleep(0.5)\n    return 1\n", {}),
            ],
        )
        register_ir(client, ir)
        r = client.post("/runs", json={"pipeline": "espera_vaga"})
        run_id = r.json()["id"]
        seen_waiting = None
        deadline = time.time() + 30
        while time.time() < deadline:
            data = client.get(f"/runs/{run_id}").json()
            tk = _tasks(data)
            if tk["esperar"]["state"] == "WAITING":
                seen_waiting = tk["esperar"]
            if data["state"] in TERMINAL:
                break
            time.sleep(0.1)
        run = wait_run(client, run_id)
    assert run["state"] == "SUCCESS", run
    assert seen_waiting is not None and seen_waiting["next_check_at"] is not None
    assert seen_waiting["next_attempt_at"] is None
    tk = _tasks(run)
    # com uma vaga só, `outro` roda enquanto o wait espera entre verificações
    assert _ts(tk["outro"]["attempts"][0]["finished_at"]) < _ts(tk["esperar"]["attempts"][0]["finished_at"])


def test_cancel_while_waiting(client):
    register_ir(client, _wait_pipeline("espera_cancela", "return False", {"interval_s": 5, "max_wait_s": 60}))
    run_id = client.post("/runs", json={"pipeline": "espera_cancela"}).json()["id"]
    deadline = time.time() + 20
    while time.time() < deadline:
        if _tasks(client.get(f"/runs/{run_id}").json())["esperar"]["state"] == "WAITING":
            break
        time.sleep(0.1)
    assert client.post(f"/runs/{run_id}:cancel").status_code in (200, 202)
    run = wait_run(client, run_id, timeout=20)
    assert run["state"] == "CANCELLED"
    assert _tasks(run)["esperar"]["state"] == "CANCELLED"


def test_retry_wait_shows_next_attempt(server_factory):
    handle = server_factory(retry_backoff_base_s=3, retry_backoff_max_s=3)
    with handle.client() as client:
        ir = inline_pipeline(
            "proxima_tentativa",
            [("falhar", "step", "def falhar():\n    raise RuntimeError('x')\n", {"retries": 1})],
        )
        register_ir(client, ir)
        run_id = client.post("/runs", json={"pipeline": "proxima_tentativa"}).json()["id"]
        seen = None
        deadline = time.time() + 20
        while time.time() < deadline and seen is None:
            tk = _tasks(client.get(f"/runs/{run_id}").json())["falhar"]
            if tk["state"] == "RETRY_WAIT":
                seen = tk
            time.sleep(0.1)
        wait_run(client, run_id)
    assert seen is not None and seen["next_attempt_at"] is not None  # D-10
    assert seen["next_check_at"] is None
