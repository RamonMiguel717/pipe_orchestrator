"""CLI da Sprint 2: schedules, secrets, runs cancel/prune, período e configure.

Critérios: S2-01, S2-08, S2-11, S2-16, S2-17.
"""

from __future__ import annotations

import json
import time

import pytest
from typer.testing import CliRunner

from pipeorc.cli.main import app
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

runner = CliRunner()


def _cli(*args: str, input: str | None = None):
    return runner.invoke(app, list(args), env={"COLUMNS": "220"}, input=input, catch_exceptions=False)


@pytest.fixture
def cli_env(live_server, monkeypatch):
    monkeypatch.setenv("PIPEORC_HOME", str(live_server.home))
    monkeypatch.setenv("PIPEORC_PORT", str(live_server.settings.port))
    return live_server


def test_schedules_commands(cli_env, client, exemplo_etl):
    reg = _cli("register", str(exemplo_etl))
    assert reg.exit_code == 0 and "agendamento ativo (0 6 * * *)" in reg.output

    add = _cli(
        "schedules", "add", "etl_vendas", "*/15 * * * *", "--tz", "America/Sao_Paulo", "--missed", "run_once"
    )
    assert add.exit_code == 0 and "próximos disparos" in add.output
    items = json.loads(_cli("schedules", "list", "--json").output)
    assert {s["source"] for s in items} == {"definition", "manual"}
    manual = next(s for s in items if s["source"] == "manual")
    assert manual["timezone"] == "America/Sao_Paulo" and manual["missed_policy"] == "run_once"
    table = _cli("schedules", "list")
    assert "definição" in table.output and "manual" in table.output

    assert "desabilitado" in _cli("schedules", "disable", manual["id"]).output
    assert "habilitado" in _cli("schedules", "enable", manual["id"]).output
    assert _cli("schedules", "rm", manual["id"]).exit_code == 0
    assert len(json.loads(_cli("schedules", "list", "--json").output)) == 1

    bad = _cli("schedules", "add", "etl_vendas", "todo dia")
    assert bad.exit_code == 1 and "Expressão cron inválida" in bad.output
    assert "nenhum" not in _cli("pipelines").output.lower()


def test_secrets_commands(cli_env):
    created = _cli("secrets", "set", "DB_URL", "--value", "valor-1")
    assert created.exit_code == 0 and "criado" in created.output
    from_stdin = _cli("secrets", "set", "DB_URL", "--stdin", input="valor-2\n")
    assert from_stdin.exit_code == 0 and "atualizado" in from_stdin.output
    prompted = _cli("secrets", "set", "API_KEY", input="valor-3\n")
    assert prompted.exit_code == 0 and "valor-3" not in prompted.output
    listing = _cli("secrets", "list")
    assert "DB_URL" in listing.output and "API_KEY" in listing.output and "valor" not in listing.output
    assert _cli("secrets", "rm", "API_KEY").exit_code == 0
    assert _cli("secrets", "rm", "API_KEY").exit_code == 1
    assert [s["name"] for s in json.loads(_cli("secrets", "list", "--json").output)] == ["DB_URL"]
    assert _cli("secrets", "set", "X", "--value", "").exit_code == 2


def test_runs_cancel_prune_period_and_configure(cli_env, client):
    slow = "import time\ndef s():\n    time.sleep(30)\n"
    register_ir(client, inline_pipeline("lenta", [("s", "step", slow, {})]))
    run_id = client.post("/runs", json={"pipeline": "lenta"}).json()["id"]
    deadline = time.time() + 20
    while client.get(f"/runs/{run_id}").json()["tasks"][0]["state"] != "RUNNING" and time.time() < deadline:
        time.sleep(0.1)
    out = _cli("runs", "cancel", run_id)
    assert out.exit_code == 0 and "solicitado" in out.output
    deadline = time.time() + 20
    while client.get(f"/runs/{run_id}").json()["state"] != "CANCELLED" and time.time() < deadline:
        time.sleep(0.1)
    assert _cli("runs", "cancel", run_id).exit_code == 1  # já terminou

    register_ir(client, inline_pipeline("rapida", [("a", "step", "def a():\n    return 1\n", {})]))
    for _ in range(3):
        run_and_wait(client, "rapida")
    assert len(json.loads(_cli("runs", "--json", "--pipeline", "rapida").output)["items"]) == 3
    assert (
        json.loads(_cli("runs", "--json", "--since", "2000-01-01", "--until", "2000-01-02").output)["items"]
        == []
    )
    assert _cli("runs", "--since", "ontem").exit_code == 1

    dry = _cli("runs", "prune", "--keep", "1", "--dry-run")
    assert dry.exit_code == 0 and "Seriam removidos 2" in dry.output
    done = json.loads(_cli("runs", "prune", "--keep", "1", "--json").output)
    assert done["count"] == 2
    assert _cli("runs", "prune").exit_code == 1  # sem regra e sem configuração

    conf = _cli("configure", "rapida", "--max-parallel-runs", "3")
    assert conf.exit_code == 0 and "até 3 run(s)" in conf.output
    assert client.get("/pipelines/rapida").json()["max_parallel_runs"] == 3
    assert _cli("configure", "rapida").exit_code == 2
