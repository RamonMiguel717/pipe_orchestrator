"""Operação do servidor pela API (/system): o que o pipeorc-menu.cmd faz, exposto para a interface.

Os testes nunca criam o processo de manutenção de verdade: ele esperaria o "servidor" sair, e aqui o servidor
roda dentro do próprio pytest.
"""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime

import httpx
import pytest

import pipeorc
from pipeorc import doctor, maintenance
from pipeorc.server.api.v1 import system as system_api


@pytest.fixture
def spawned(monkeypatch):
    """Troca a criação do processo de manutenção por um registro das chamadas."""
    calls: list[dict] = []

    def fake_spawn(action, **kwargs):
        calls.append({"action": action, **kwargs})
        maintenance.write_state(kwargs["home"], replace=True, action=action, state="running", helper_pid=None)
        return 4242

    monkeypatch.setattr(maintenance, "spawn", fake_spawn)
    return calls


def _wait_down(base_url: str, seconds: float = 15) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            httpx.get(base_url + "/api/v1/health", timeout=0.5)
        except httpx.HTTPError:
            return True
        time.sleep(0.1)
    return False


def test_system_reports_this_process(client, live_server):
    info = client.get("/system").json()
    assert info["version"] == pipeorc.__version__
    assert info["pid"] == os.getpid()
    assert len(info["boot_id"]) == 32
    assert info["url"] == live_server.base_url
    assert info["data_dir"] == str(live_server.home.resolve())
    assert datetime.fromisoformat(info["started_at"]) <= datetime.now(UTC)
    assert info["controllable"] is True
    assert (info["active_runs"], info["pending_runs"]) == (0, 0)
    assert info["maintenance"] is None
    # os testes rodam do checkout: há o que atualizar por aqui
    assert info["update"]["available"] is True and info["update"]["repo"]
    assert client.get("/system/maintenance").json() is None


def test_system_needs_the_token(live_server):
    with live_server.client(token=None) as anon:
        assert anon.get("/system").status_code == 401
        assert anon.post("/system:stop").status_code == 401


def test_doctor_has_the_rows_of_the_cli_without_the_cli_hint(client, monkeypatch):
    fake = doctor.ProductContainer("abc", "pipeorc-x-1", "exited", "run1", "passo")
    monkeypatch.setattr(system_api, "docker_ready", lambda checks: True)
    monkeypatch.setattr(system_api, "orphan_containers", lambda home, alive: [fake])
    body = client.get("/system/doctor").json()
    rows = {row["name"]: row for row in body["rows"]}
    # docker_sharing só aparece com Docker Desktop sem WSL2 (D-22): depende da máquina
    names = [name for name in rows if name != "docker_sharing"]
    # plugins (S4-04): uma linha "plugins" sem nenhum, ou uma "plugin:<nome>" por plugin instalado
    plugin_rows = [n for n in names if n == "plugins" or n.startswith("plugin:")]
    assert plugin_rows and names.index(plugin_rows[0]) == 4
    names = [n for n in names if n not in plugin_rows]
    assert names == ["python", "data_dir", "port", "docker", "server", "token", "containers"]
    assert rows["server"]["status"] == "ok" and pipeorc.__version__ in rows["server"]["message"]
    assert rows["token"]["status"] == "ok"
    assert body["orphans"] == 1
    assert "pipeorc-x-1" in rows["containers"]["message"]
    assert "doctor --clean" not in rows["containers"]["message"]


def test_doctor_without_docker_has_no_containers_row(client, monkeypatch):
    monkeypatch.setattr(system_api, "docker_ready", lambda checks: False)
    body = client.get("/system/doctor").json()
    assert "containers" not in {row["name"] for row in body["rows"]}
    assert body["orphans"] == 0


def test_doctor_clean_removes_orphans_or_explains(client, monkeypatch):
    fake = doctor.ProductContainer("abc", "pipeorc-x-1", "exited", "run1", "passo")
    removed: list[list[str]] = []
    monkeypatch.setattr(system_api, "orphan_containers", lambda home, alive: [fake])
    monkeypatch.setattr(system_api, "remove_containers", lambda ids: removed.append(ids) or len(ids))
    assert client.post("/system/doctor:clean").json() == {"removed": 1}
    assert removed == [["abc"]]

    def broken(home, alive):
        raise RuntimeError("docker fora do ar")

    monkeypatch.setattr(system_api, "orphan_containers", broken)
    monkeypatch.setattr(
        system_api, "docker_status", lambda: doctor.DockerStatus("not_running", "Docker parado.")
    )
    r = client.post("/system/doctor:clean")
    assert r.status_code == 409
    assert r.json()["error"] == {"code": "docker_unavailable", "message": "Docker parado.", "details": []}


def test_stop_ends_the_server_and_forgets_its_pid(client, live_server):
    live_server.settings.pid_path.write_text(str(os.getpid()), encoding="utf-8")
    boot = client.get("/system").json()["boot_id"]
    r = client.post("/system:stop")
    assert r.status_code == 202 and r.json() == {"action": "stop", "boot_id": boot}
    assert _wait_down(live_server.base_url)
    assert not live_server.settings.pid_path.exists()
    state = json.loads(maintenance.state_path(live_server.home).read_text(encoding="utf-8"))
    assert (state["action"], state["state"]) == ("stop", "done")


def test_stop_leaves_a_pid_file_that_is_not_ours(client, live_server):
    live_server.settings.pid_path.write_text("1", encoding="utf-8")
    assert client.post("/system:stop").status_code == 202
    assert _wait_down(live_server.base_url)
    assert live_server.settings.pid_path.read_text(encoding="utf-8") == "1"


def test_restart_hands_over_to_the_maintenance_process(client, live_server, spawned):
    boot = client.get("/system").json()["boot_id"]
    r = client.post("/system:restart")
    assert r.status_code == 202 and r.json() == {"action": "restart", "boot_id": boot}
    (call,) = spawned
    assert call["action"] == "restart"
    assert call["server_pid"] == os.getpid()
    assert (call["home"], call["port"]) == (live_server.settings.home, live_server.settings.port)
    assert call["boot_id"] == boot and call["repo"] is None
    assert _wait_down(live_server.base_url)


def test_update_passes_the_checkout_and_is_refused_outside_one(
    client, live_server, spawned, monkeypatch, root
):
    monkeypatch.setattr(maintenance, "checkout_root", lambda: None)
    r = client.post("/system:update")
    assert r.status_code == 409 and r.json()["error"]["code"] == "update_unavailable"
    info = client.get("/system").json()["update"]
    assert info["available"] is False and "pipx" in info["reason"]
    assert spawned == []

    monkeypatch.setattr(maintenance, "checkout_root", lambda: root)
    assert client.post("/system:update").status_code == 202
    assert spawned[0]["action"] == "update" and spawned[0]["repo"] == root
    assert _wait_down(live_server.base_url)


def test_only_one_maintenance_at_a_time(client, live_server, spawned):
    maintenance.write_state(
        live_server.home, replace=True, action="update", state="running", helper_pid=os.getpid()
    )
    for action in ("stop", "restart", "update"):
        r = client.post(f"/system:{action}")
        assert r.status_code == 409 and r.json()["error"]["code"] == "maintenance_running"
    assert spawned == []
    shown = client.get("/system").json()["maintenance"]
    assert (shown["action"], shown["state"]) == ("update", "running")


def test_a_maintenance_whose_process_died_is_shown_as_failed(client, live_server):
    maintenance.write_state(live_server.home, replace=True, action="update", state="running", helper_pid=0)
    maintenance.log_path(live_server.home).write_text("linha 1\nlinha 2\n", encoding="utf-8")
    last = client.get("/system/maintenance").json()
    assert last["state"] == "failed" and "interrompida" in last["message"]
    assert last["log"] == "linha 1\nlinha 2\n"


def test_server_that_cannot_stop_itself_says_so(client, live_server):
    live_server.server.config.app.state.pipeorc.request_shutdown = None
    assert client.get("/system").json()["controllable"] is False
    r = client.post("/system:restart")
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_controllable"
    assert httpx.get(live_server.base_url + "/api/v1/health").status_code == 200


def test_doctor_project_dirs_come_from_registered_files(live_server, client, exemplo_etl):
    """D-22: as pastas dos projetos registrados entram na checagem de compartilhamento do Docker Desktop."""
    from pipeorc.server.api.v1.system import project_dirs
    from pipeorc.server.storage.db import make_engine, make_session_factory
    from tests.integration.conftest import inline_pipeline, register_example, register_ir

    register_example(client, exemplo_etl)
    register_ir(client, inline_pipeline("sem_arquivo", [("a", "step", "def a():\n    return 1\n", {})]))
    with make_session_factory(make_engine(live_server.settings.db_url))() as s:
        assert project_dirs(s) == [exemplo_etl.parent]
    rows = client.get("/system/doctor").json()["rows"]
    assert {"python", "docker", "server", "token"} <= {r["name"] for r in rows}
