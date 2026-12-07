"""S0-34 / S0-35 / S0-36 / S0-37 — CLI contra um servidor real."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import time
import tomllib

import pytest
import yaml
from typer.testing import CliRunner

from pipeorc.cli.main import app
from tests.integration.conftest import free_port

runner = CliRunner()
COMMANDS = [
    "init",
    "doctor",
    "ui",
    "server",
    "register",
    "pipelines",
    "show",
    "run",
    "runs",
    "logs",
    "ir",
    "export",
    "import",
]


def _cli(*args: str, env: dict | None = None):
    return runner.invoke(app, list(args), env={"COLUMNS": "220", **(env or {})}, catch_exceptions=False)


@pytest.fixture
def cli_env(live_server, monkeypatch):
    """A CLI lê PIPEORC_HOME/PIPEORC_PORT: aponta para o servidor de teste."""
    monkeypatch.setenv("PIPEORC_HOME", str(live_server.home))
    monkeypatch.setenv("PIPEORC_PORT", str(live_server.settings.port))
    return live_server


def test_register_with_redirected_output_on_a_cp1252_console(cli_env, exemplo_etl, python):
    """Windows: com a saída redirecionada, o "✔" derrubava o comando e o registro ficava pela metade."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env.update(PYTHONIOENCODING="cp1252", COLUMNS="220")
    r = subprocess.run(
        [python, "-c", "from pipeorc.cli.main import app; app()", "register", str(exemplo_etl)],
        capture_output=True,
        env=env,
    )
    assert r.returncode == 0, r.stderr.decode("cp1252", "replace")
    assert "etl_vendas registrada como versão 1" in r.stdout.decode("cp1252")


def test_help_lists_commands_in_ptbr():
    r = _cli("--help")
    assert r.exit_code == 0
    for cmd in COMMANDS:
        assert cmd in r.output, cmd
    assert "Orquestrador" in r.output
    v = _cli("--version")
    root = pathlib.Path(__file__).resolve().parents[2]
    expected = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    web = json.loads((root / "web" / "package.json").read_text(encoding="utf-8"))["version"]
    assert v.exit_code == 0 and f"pipeorc {expected}" in v.output
    assert web == expected, "versão da interface diferente da do pacote"


def test_init_twice_and_doctor_json(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("PIPEORC_HOME", str(home))
    # porta livre: um servidor de verdade na 7421 (a padrão) faria o doctor responder "ok"
    monkeypatch.setenv("PIPEORC_PORT", str(free_port()))
    r = _cli("init")
    assert r.exit_code == 0 and "Token da API" in r.output and "po_" in r.output
    r2 = _cli("init")
    assert r2.exit_code == 0 and "nada foi sobrescrito" in r2.output
    d = _cli("doctor", "--json")
    assert d.exit_code == 0
    rows = {row["name"]: row for row in json.loads(d.output)}
    assert rows["python"]["status"] == "ok" and rows["token"]["status"] == "ok"
    assert rows["docker"]["data"]["status"] in {"ready", "not_running", "not_installed", "unknown"}
    assert rows["server"]["status"] == "warn"
    table = _cli("doctor")
    assert table.exit_code == 0 and "Diagnóstico" in table.output


def test_doctor_warns_sync_folder(tmp_path, monkeypatch):
    home = tmp_path / "OneDrive" / "pipeorc"
    monkeypatch.setenv("PIPEORC_HOME", str(home))
    _cli("init")
    rows = {row["name"]: row for row in json.loads(_cli("doctor", "--json").output)}
    assert rows["data_dir"]["status"] == "warn" and "sincronizada" in rows["data_dir"]["message"]


def test_register_show_run_watch_runs_logs_export_import(cli_env, exemplo_etl, tmp_path):
    r = _cli("register", str(exemplo_etl))
    assert r.exit_code == 0, r.output
    assert "etl_vendas registrada como versão 1" in r.output

    again = _cli("register", str(exemplo_etl))
    assert "sem mudanças" in again.output

    p = _cli("pipelines")
    assert p.exit_code == 0 and "etl_vendas" in p.output and "0 6 * * *" in p.output
    pj = json.loads(_cli("pipelines", "--json").output)
    assert pj[0]["name"] == "etl_vendas"

    s = _cli("show", "etl_vendas")
    assert (
        s.exit_code == 0
        and "transformar" in s.output
        and "validar" in s.output
        and "vendas←extrair_vendas" in s.output
    )

    w = _cli("run", "etl_vendas", "--watch", "--param", "tabela=tabela_cli")
    assert w.exit_code == 0, w.output
    assert "[carregar] SUCCESS" in w.output and "Run terminou em SUCCESS" in w.output
    assert "[extrair_vendas] QUEUED" in w.output  # replay: nenhuma transição inicial se perde
    assert "gravando" in w.output and "tabela_cli" in w.output  # logs interleaved

    rl = json.loads(_cli("runs", "--json", "--pipeline", "etl_vendas").output)
    assert rl["items"] and rl["items"][0]["state"] == "SUCCESS"
    run_id = rl["items"][0]["id"]
    assert run_id in _cli("runs").output

    lg = _cli("logs", run_id, "carregar")
    assert lg.exit_code == 0 and "tabela_cli" in lg.output
    lg_all = _cli("logs", run_id, "--tail", "1")
    assert lg_all.exit_code == 0 and "notificar" in lg_all.output
    assert _cli("logs", run_id, "nao_existe").exit_code == 1

    ex = _cli("export", "etl_vendas")
    assert ex.exit_code == 0 and yaml.safe_load(ex.output)["pipeline"]["name"] == "etl_vendas"
    out = tmp_path / "etl.yaml"
    assert _cli("export", "etl_vendas", "-o", str(out)).exit_code == 0 and out.exists()
    imp = _cli("import", str(out))
    assert imp.exit_code == 0 and "sem mudanças" in imp.output
    data = yaml.safe_load(out.read_text(encoding="utf-8"))
    data["pipeline"]["name"] = "etl_importada"
    out2 = tmp_path / "etl2.yaml"
    out2.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert "etl_importada registrada como versão 1" in _cli("import", str(out2)).output
    bad = tmp_path / "ruim.yaml"
    bad.write_text("pipeline: {name: x}\n", encoding="utf-8")
    assert _cli("import", str(bad)).exit_code == 1

    sch = _cli("ir", "schema")
    assert sch.exit_code == 0 and '"pipeorc/ir/0.1"' in sch.output


def test_run_watch_exit_code_on_failure(cli_env, tmp_path):
    mod = tmp_path / "falha.py"
    mod.write_text(
        "from pipeorc import pipeline, step, test\n"
        "@step\ndef a():\n    return 1\n"
        "@test\ndef t(x):\n    assert x == 2, 'esperava 2'\n"
        "@step\ndef b():\n    return 2\n"
        "@pipeline\ndef falhando():\n    x = a()\n    t(x)\n    b()\n",
        encoding="utf-8",
    )
    assert _cli("register", str(mod)).exit_code == 0
    w = _cli("run", "falhando", "--watch")
    assert w.exit_code == 1
    assert "[t] FAILED" in w.output and "[b] SKIPPED" in w.output and "esperava 2" in w.output

    nw = _cli("run", "falhando")
    assert nw.exit_code == 0 and "Run " in nw.output and "criado" in nw.output
    assert _cli("run", "falhando", "--param", "semigual").exit_code == 2
    assert _cli("run", "nao_existe").exit_code == 1


def test_register_errors(cli_env, tmp_path):
    bad = tmp_path / "ruim.py"
    bad.write_text(
        "from pipeorc import pipeline, step\n@step\ndef a(x): ...\n@pipeline\ndef p():\n    a(1, 2)\n",
        encoding="utf-8",
    )
    r = _cli("register", str(bad))
    assert r.exit_code == 1 and "Erro nas tags" in r.output and "não bate" in r.output
    broken = tmp_path / "quebrado.py"
    broken.write_text("import nao_existe_mesmo\n", encoding="utf-8")
    r = _cli("register", str(broken))
    assert r.exit_code == 1 and "Não foi possível importar" in r.output
    assert _cli("register", str(tmp_path / "sumiu.py")).exit_code == 2
    empty = tmp_path / "vazio.py"
    empty.write_text("x = 1\n", encoding="utf-8")
    assert _cli("register", str(empty)).exit_code == 2

    folder = tmp_path / "pasta"
    folder.mkdir()
    (folder / "um.py").write_text(
        "from pipeorc import pipeline, step\n@step\ndef a(): ...\n@pipeline\ndef um():\n    a()\n",
        encoding="utf-8",
    )
    (folder / "_privado.py").write_text("raise SystemExit(9)\n", encoding="utf-8")
    r = _cli("register", str(folder))
    assert r.exit_code == 0 and "um registrada" in r.output


def test_no_server_exit_code(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("PIPEORC_HOME", str(home))
    monkeypatch.setenv("PIPEORC_PORT", "1")  # nada escuta aqui
    _cli("init")
    r = _cli("pipelines")
    assert r.exit_code == 3 and "servidor" in r.output.lower()
    assert _cli("server", "status").exit_code == 3


def test_server_start_detach_status_stop(tmp_path, monkeypatch):
    from tests.integration.conftest import free_port

    home = tmp_path / "home"
    port = free_port()
    monkeypatch.setenv("PIPEORC_HOME", str(home))
    monkeypatch.setenv("PIPEORC_PORT", str(port))
    assert _cli("server", "start").exit_code == 2  # sem init
    _cli("init")
    try:
        r = _cli("server", "start", "--detach")
        assert r.exit_code == 0, r.output
        assert "segundo plano" in r.output and (home / "server.pid").exists()
        st = json.loads(_cli("server", "status", "--json").output)
        assert st["alive"] is True and st["pid"]
        assert "já está respondendo" in _cli("server", "start", "--detach").output
        assert _cli("pipelines").exit_code == 0
        assert _cli("ui", "--no-browser").exit_code == 0
    finally:
        stop = _cli("server", "stop")
    assert stop.exit_code == 0 and "parado" in stop.output
    deadline = time.time() + 10
    while time.time() < deadline and _cli("server", "status").exit_code == 0:
        time.sleep(0.3)
    assert _cli("server", "status").exit_code == 3
    assert not (home / "server.pid").exists()
    # parou a pedido (o servidor encerrou sozinho e deixou anotado), não por ter sido morto
    state = json.loads((home / "maintenance.json").read_text(encoding="utf-8"))
    assert (state["action"], state["state"]) == ("stop", "done")


def test_server_stop_kills_the_server_that_does_not_answer_the_request(tmp_path, monkeypatch):
    from pipeorc.cli import local_ops
    from tests.integration.conftest import free_port

    home = tmp_path / "home"
    monkeypatch.setenv("PIPEORC_HOME", str(home))
    monkeypatch.setenv("PIPEORC_PORT", str(free_port()))
    _cli("init")
    try:
        assert _cli("server", "start", "--detach").exit_code == 0
        monkeypatch.setattr(local_ops, "ask_to_stop", lambda settings: False)
    finally:
        stop = _cli("server", "stop")
    assert stop.exit_code == 0 and "Servidor parado." in stop.output
    assert _cli("server", "status").exit_code == 3
    assert not (home / "server.pid").exists() and not (home / "maintenance.json").exists()


def test_server_stop_spares_another_program_that_got_the_same_pid(tmp_path, monkeypatch, python):
    """O servidor morreu sem apagar o server.pid e o número foi para outro programa: não é para matar."""
    home = tmp_path / "home"
    monkeypatch.setenv("PIPEORC_HOME", str(home))
    monkeypatch.setenv("PIPEORC_PORT", "1")  # nada escuta aqui
    _cli("init")
    other = subprocess.Popen([python, "-c", "import time; time.sleep(60)"])
    try:
        pid_file = home / "server.pid"
        pid_file.write_text(str(other.pid), encoding="utf-8")
        long_ago = time.time() - 3600
        os.utime(pid_file, (long_ago, long_ago))  # o arquivo é mais velho que o processo
        r = _cli("server", "stop")
        assert r.exit_code == 0 and "não existe mais" in r.output and "Servidor parado." not in r.output
        time.sleep(0.5)
        assert other.poll() is None
        assert not pid_file.exists()
    finally:
        other.kill()
        other.wait()


def test_cli_talks_only_through_api(root: pathlib.Path):
    src = (root / "pipeorc" / "cli" / "main.py").read_text(encoding="utf-8")
    assert "pipeorc.server" not in src.replace("from pipeorc.cli import local_ops", "")
    assert "sqlalchemy" not in src and "sqlite" not in src
