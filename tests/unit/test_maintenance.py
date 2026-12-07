"""Processo de manutenção (reiniciar / atualizar e reiniciar), sem ligar nem desligar servidor nenhum."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pipeorc import maintenance


@pytest.fixture
def home(tmp_path: Path) -> Path:
    h = tmp_path / "home"
    h.mkdir()
    return h


@pytest.fixture
def offline(monkeypatch, home):
    """Servidor antigo já saiu, porta livre, e o "novo servidor" só é anotado."""
    started: list[tuple] = []
    monkeypatch.setattr(maintenance, "pid_alive", lambda pid: False)
    monkeypatch.setattr(maintenance, "port_open", lambda host, port: False)
    monkeypatch.setattr(maintenance, "health_ok", lambda url: True)
    monkeypatch.setattr(maintenance, "start_server", lambda *args: started.append(args) or 99)
    monkeypatch.setattr(maintenance, "START_WAIT_S", 0.2)
    return started


def _state(home: Path) -> dict:
    return json.loads(maintenance.state_path(home).read_text(encoding="utf-8"))


def test_state_is_merged_and_replaced(home):
    assert maintenance.read_state(home) is None
    maintenance.write_state(home, action="restart", state="running", helper_pid=os.getpid())
    maintenance.write_state(home, step="starting")
    assert maintenance.read_state(home) == {
        "action": "restart",
        "state": "running",
        "helper_pid": os.getpid(),
        "step": "starting",
    }
    maintenance.write_state(home, replace=True, action="stop", state="done")
    assert maintenance.read_state(home) == {"action": "stop", "state": "done"}
    maintenance.state_path(home).write_text("{ pela metade", encoding="utf-8")
    assert maintenance.read_state(home) is None


def test_running_state_without_its_process_reads_as_failed(home):
    done = subprocess.Popen([sys.executable, "-c", "pass"])
    done.wait()
    maintenance.write_state(home, action="update", state="running", helper_pid=done.pid)
    state = maintenance.read_state(home)
    assert state is not None and state["state"] == "failed" and "interrompida" in state["message"]
    assert _state(home)["state"] == "running"  # a leitura não reescreve o arquivo


def test_pid_alive():
    assert maintenance.pid_alive(os.getpid())
    assert not maintenance.pid_alive(0)
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert maintenance.pid_alive(child.pid)
    finally:
        child.kill()
        child.wait()
    assert not maintenance.pid_alive(child.pid)


def test_process_start_time_tells_a_new_process_from_an_old_file(python):
    import time

    before = time.time()
    proc = subprocess.Popen([python, "-c", "import time; time.sleep(30)"])
    try:
        started = maintenance.process_started_at(proc.pid)
        if started is None:  # sistema sem /proc: não há como conferir
            pytest.skip("este sistema não informa quando o processo foi criado")
        assert before - 2 <= started <= time.time() + 2
    finally:
        proc.kill()
        proc.wait()
    if sys.platform == "win32":
        assert maintenance.process_started_at(0) is None


def test_log_tail_starts_at_a_line(home):
    assert maintenance.read_log(home) == ""
    maintenance.log_path(home).write_text("".join(f"linha {i}\n" for i in range(100)), encoding="utf-8")
    tail = maintenance.read_log(home, max_bytes=50)
    assert tail.endswith("linha 99\n") and tail.startswith("linha ") and len(tail) < 50
    assert maintenance.read_log(home).startswith("linha 0\n")


def test_log_comes_without_terminal_colour_codes(home):
    maintenance.log_path(home).write_bytes(
        b"\x1b[36mvite v7\x1b[39m building\r\n\x1b[32m\xe2\x9c\x93\x1b[39m built\r\n"
    )
    assert maintenance.read_log(home) == "vite v7 building\n✓ built\n"


def test_checkout_root_is_this_repository(root):
    assert maintenance.checkout_root() == root
    assert maintenance.lockfile(root) == root / "requirements-dev.lock"


def test_update_steps(tmp_path):
    repo = tmp_path / "repo"
    (repo / "web").mkdir(parents=True)
    (repo / "requirements.lock").write_text("", encoding="utf-8")
    (repo / "web" / "package.json").write_text("{}", encoding="utf-8")
    npm = str(tmp_path / "node" / "npm.cmd")

    keys = [s.key for s in maintenance.update_steps(repo, "py", None)]
    assert keys == ["deps", "package"]  # sem Node, a interface fica como está

    steps = maintenance.update_steps(repo, "py", npm)
    assert [s.key for s in steps] == ["deps", "package", "ui_deps", "ui_build"]
    assert steps[0].argv[-2:] == ["-r", "requirements.lock"] and steps[0].cwd == repo
    assert steps[1].argv[-3:] == ["--no-deps", "-e", "."]
    assert steps[3].argv == [npm, "run", "--silent", "build"] and steps[3].cwd == repo / "web"
    assert steps[3].extra_path == str(tmp_path / "node")
    assert all(s.label and not s.label.startswith("maintenance.") for s in steps)

    (repo / "web" / "node_modules").mkdir()
    assert [s.key for s in maintenance.update_steps(repo, "py", npm)] == ["deps", "package", "ui_build"]


@pytest.mark.skipif(sys.platform != "win32", reason="pastas padrão do Node no Windows")
def test_find_npm_falls_back_to_the_default_folders(monkeypatch, tmp_path):
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: None)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "nada"))
    assert maintenance.find_npm() is None
    node = tmp_path / "Programs" / "nodejs"
    node.mkdir(parents=True)
    (node / "npm.cmd").write_text("", encoding="utf-8")
    assert maintenance.find_npm() == str(node / "npm.cmd")


def test_run_step_reports_exit_code_and_missing_program(tmp_path):
    ok = maintenance.Step("deps", [sys.executable, "-c", "print('feito')"], tmp_path)
    bad = maintenance.Step("deps", [sys.executable, "-c", "raise SystemExit(3)"], tmp_path)
    gone = maintenance.Step("deps", [str(tmp_path / "nao_existe.exe")], tmp_path, extra_path=str(tmp_path))
    assert maintenance.run_step(ok) == 0
    assert maintenance.run_step(bad) == 3
    assert maintenance.run_step(gone) == 127


def test_restart_waits_for_the_old_server_and_starts_a_new_one(home, offline):
    (home / "server.pid").write_text("123", encoding="utf-8")
    maintenance.write_state(home, replace=True, action="restart", state="running")
    assert maintenance.run("restart", home, "127.0.0.1", 7999, 123, None) == 0
    assert offline == [(home, "127.0.0.1", 7999)]
    assert not (home / "server.pid").exists()  # o de verdade é regravado por start_server
    state = _state(home)
    assert (state["state"], state["step"], state["message"]) == ("done", "", "Servidor reiniciado.")
    assert state["finished_at"]


def test_restart_forces_a_server_that_does_not_leave(home, offline, monkeypatch):
    alive = {"value": True}
    killed: list[int] = []
    monkeypatch.setattr(maintenance, "STOP_WAIT_S", 0.1)
    monkeypatch.setattr(maintenance, "pid_alive", lambda pid: alive["value"])
    monkeypatch.setattr(maintenance, "kill", lambda pid: (killed.append(pid), alive.update(value=False)))
    assert maintenance.run("restart", home, "127.0.0.1", 7999, 123, None) == 0
    assert killed == [123]


def test_update_runs_the_steps_in_order(home, offline, monkeypatch, tmp_path):
    ran: list[str] = []
    monkeypatch.setattr(maintenance, "find_npm", lambda: "npm")
    monkeypatch.setattr(
        maintenance,
        "update_steps",
        lambda repo, python, npm: [maintenance.Step(k, [k], repo) for k in ("deps", "package", "ui_build")],
    )
    monkeypatch.setattr(maintenance, "run_step", lambda step: ran.append(step.key) or 0)
    assert maintenance.run("update", home, "127.0.0.1", 7999, 123, tmp_path) == 0
    assert ran == ["deps", "package", "ui_build"]
    assert _state(home)["message"] == "pipeorc atualizado e servidor reiniciado."
    assert _state(home)["notes"] == []


def test_update_that_fails_still_brings_the_server_back(home, offline, monkeypatch, tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "package.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(maintenance, "find_npm", lambda: None)
    monkeypatch.setattr(
        maintenance,
        "update_steps",
        lambda repo, python, npm: [maintenance.Step(k, [k], repo) for k in ("deps", "package")],
    )
    ran: list[str] = []
    monkeypatch.setattr(maintenance, "run_step", lambda step: ran.append(step.key) or 1)
    assert maintenance.run("update", home, "127.0.0.1", 7999, 123, tmp_path) == 1
    assert ran == ["deps"]  # para no primeiro passo que falha
    assert len(offline) == 1  # e mesmo assim religa o servidor
    state = _state(home)
    assert state["state"] == "failed" and "Dependências Python" in state["message"]
    assert state["notes"] == ["Node.js não encontrado: a interface não foi refeita."]


def test_server_that_does_not_come_back_is_a_failure(home, offline, monkeypatch):
    monkeypatch.setattr(maintenance, "health_ok", lambda url: False)
    assert maintenance.run("restart", home, "127.0.0.1", 7999, 123, None) == 1
    state = _state(home)
    assert state["state"] == "failed" and "server.out.log" in state["message"]


def test_main_records_an_unexpected_error(home, monkeypatch, capsys):
    def boom(*args):
        raise RuntimeError("disco cheio")

    monkeypatch.setattr(maintenance, "run", boom)
    argv = ["restart", "--home", str(home), "--host", "127.0.0.1", "--port", "7999", "--server-pid", "1"]
    assert maintenance.main(argv) == 1
    assert _state(home)["state"] == "failed"
    assert "RuntimeError: disco cheio" in capsys.readouterr().out


def test_spawn_writes_the_state_and_detaches(home, monkeypatch, tmp_path):
    seen: dict = {}

    class FakePopen:
        pid = 777

        def __init__(self, cmd, **kwargs):
            seen["cmd"] = cmd
            seen["kwargs"] = kwargs

    monkeypatch.setattr(maintenance.subprocess, "Popen", FakePopen)
    pid = maintenance.spawn(
        "update", home=home, host="127.0.0.1", port=7999, server_pid=55, boot_id="abc", repo=tmp_path
    )
    assert pid == 777
    assert seen["cmd"][:4] == [sys.executable, "-m", "pipeorc.maintenance", "update"]
    assert seen["cmd"][4:] == [
        "--home",
        str(home),
        "--host",
        "127.0.0.1",
        "--port",
        "7999",
        "--server-pid",
        "55",
        "--repo",
        str(tmp_path),
    ]
    assert seen["kwargs"]["cwd"] == str(home)
    state = _state(home)
    assert (state["action"], state["state"], state["step"]) == ("update", "running", "stopping")
    assert (state["helper_pid"], state["boot_id"]) == (777, "abc")
    assert maintenance.log_path(home).read_bytes() == b""  # registro novo a cada operação
    with pytest.raises(ValueError):
        maintenance.spawn("format", home=home, host="h", port=1, server_pid=1, boot_id="x")


def test_start_server_writes_the_pid_like_the_cli(home, monkeypatch):
    seen: dict = {}

    class FakePopen:
        pid = 4321

        def __init__(self, cmd, **kwargs):
            seen["cmd"] = cmd

    monkeypatch.setattr(maintenance.subprocess, "Popen", FakePopen)
    assert maintenance.start_server(home, "127.0.0.1", 7999) == 4321
    assert seen["cmd"] == [
        sys.executable,
        "-m",
        "pipeorc.server",
        "--home",
        str(home),
        "--host",
        "127.0.0.1",
        "--port",
        "7999",
    ]
    assert (home / "server.pid").read_text(encoding="utf-8") == "4321"


def test_health_and_port_probe_a_closed_port():
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    assert not maintenance.port_open("127.0.0.1", port)
    assert not maintenance.health_ok(f"http://127.0.0.1:{port}")
