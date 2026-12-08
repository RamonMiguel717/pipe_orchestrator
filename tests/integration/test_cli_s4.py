"""CLI da Sprint 4: `pipeorc alerts` e `pipeorc triggers` (S4-02, S4-11)."""

from __future__ import annotations

import json
import re
import subprocess
import sys

import httpx
import pytest
from typer.testing import CliRunner

from pipeorc.cli.main import app
from tests.helpers.http_receiver import Receiver
from tests.integration.conftest import inline_pipeline, register_ir, wait_run

runner = CliRunner()
OK = "def a():\n    return 1\n"


def _cli(*args: str):
    return runner.invoke(app, list(args), env={"COLUMNS": "220"}, catch_exceptions=False)


@pytest.fixture
def cli_env(live_server, monkeypatch):
    monkeypatch.setenv("PIPEORC_HOME", str(live_server.home))
    monkeypatch.setenv("PIPEORC_PORT", str(live_server.settings.port))
    return live_server


def test_alerts_commands(cli_env, client):
    register_ir(client, inline_pipeline("vendas", [("a", "step", OK, {})]))
    assert "nenhum alerta em vendas" in _cli("alerts", "list", "vendas").output.lower()
    channels = json.loads(_cli("alerts", "channels", "--json").output)
    assert {c["name"] for c in channels} >= {"email", "webhook"}

    with Receiver() as hook:
        add = _cli("alerts", "add", "vendas", "webhook", hook.url)
        assert add.exit_code == 0 and "pipeorc alerts test" in add.output
        (rule,) = json.loads(_cli("alerts", "list", "vendas", "--json").output)
        test = _cli("alerts", "test", rule["id"])
        assert test.exit_code == 0 and "Teste enviado por webhook" in test.output
        assert hook.received and hook.received[0]["json"]["test"] is True

    with Receiver(status=500) as broken:
        bad = json.loads(_cli("alerts", "add", "vendas", "webhook", broken.url, "--json").output)
        res = _cli("alerts", "test", bad["id"])
        assert res.exit_code == 1 and "o webhook respondeu 500" in res.output

    invalid = _cli("alerts", "add", "vendas", "email", "nao-e-email")
    assert invalid.exit_code == 1
    assert _cli("alerts", "rm", "vendas", rule["id"]).exit_code == 0
    assert len(json.loads(_cli("alerts", "list", "vendas", "--json").output)) == 1


def test_triggers_commands(cli_env, client):
    for name in ("origem", "destino"):
        register_ir(client, inline_pipeline(name, [("a", "step", OK, {})]))

    usage = _cli("triggers", "add", "destino")
    assert usage.exit_code == 2 and "--webhook ou --after" in usage.output

    created = _cli("triggers", "add", "destino", "--webhook")
    assert created.exit_code == 0
    url = next(line.strip() for line in created.output.splitlines() if "/api/v1/hooks/destino/ph_" in line)
    r = httpx.post(url, json={})
    assert r.status_code == 202
    assert wait_run(client, r.json()["run_id"])["trigger"] == "webhook"

    after = _cli("triggers", "add", "destino", "--after", "origem", "--on", "any")
    assert after.exit_code == 0 and "com qualquer resultado" in after.output
    cycle = _cli("triggers", "add", "origem", "--after", "destino")
    assert cycle.exit_code == 1 and "fecha um ciclo" in cycle.output

    table = _cli("triggers", "list", "destino").output
    assert "ph_" not in table and "/api/v1/hooks/destino/***" in table and "ao concluir" in table
    items = json.loads(_cli("triggers", "list", "destino", "--json").output)
    hook_id = next(i["id"] for i in items if i["kind"] == "webhook")
    assert _cli("triggers", "rm", "destino", hook_id).exit_code == 0
    assert httpx.post(url, json={}).status_code == 404


def test_logs_follow_without_task_follows_every_task(cli_env, client):
    """D-2: sem passo indicado, `logs --follow` segue todos ao mesmo tempo, com o nome do passo na linha."""
    slow = (
        "def {n}():\n    import time\n    for i in range(3):\n"
        "        print('{n} linha', i, flush=True)\n        time.sleep(0.4)\n"
    )
    register_ir(
        client,
        inline_pipeline(
            "dois",
            [("rapido", "step", slow.format(n="rapido"), {}), ("lento", "step", slow.format(n="lento"), {})],
        ),
    )
    run = client.post("/runs", json={"pipeline": "dois"}).json()
    res = _cli("logs", run["id"], "--follow")
    assert res.exit_code == 0, res.output
    lines = res.output.splitlines()
    # cada linha: passo │ hora texto; a hora vem também nas linhas ao vivo (achado da demonstração G4)
    stamp = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3} ")
    for name in ("rapido", "lento"):
        mine = [line.split("│", 1)[1].strip() for line in lines if line.startswith(name) and "│" in line]
        assert all(stamp.match(text) for text in mine), lines
        assert [stamp.sub("", text) for text in mine] == [f"{name} linha {i}" for i in range(3)], lines
    assert wait_run(client, run["id"])["state"] == "SUCCESS"


def test_closed_pipe_exits_quietly():
    """D-1: `pipeorc ... | more` fechado antes do fim não mostra traceback (no Windows: Errno 22)."""
    code = "import sys; sys.argv = ['pipeorc', 'ir', 'schema']; from pipeorc.cli.main import main; main()"
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdout is not None and proc.stderr is not None
    proc.stdout.read(100)
    proc.stdout.close()
    err = proc.stderr.read().decode("utf-8", "replace")
    assert proc.wait(timeout=60) == 0
    assert "Traceback" not in err and "Error" not in err, err
