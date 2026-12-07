"""Pedidos do PO fora de sprint: excluir uma pipeline com histórico e mover a pasta da pipeline."""

from __future__ import annotations

import time

from typer.testing import CliRunner

from pipeorc.cli.main import app
from pipeorc.sdk.discovery import discover
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait, wait_run

SLEEP = "import time\ndef {name}():\n    time.sleep({secs})\n    return '{name}'\n"

MODULE = """from pipeorc import extract, load, pipeline


@extract
def ler():
    return [1, 2, 3]


@load
def gravar(valores):
    print("soma", sum(valores))


@pipeline(schedule="0 6 * * *")
def mudou_de_pasta():
    gravar(ler())
"""


def test_delete_pipeline_with_runs_schedules_and_run_folders(live_server, client, exemplo_etl):
    """Antes, a exclusão dava 500 (FOREIGN KEY) assim que a pipeline tinha um run."""
    reg = register_ir(client, discover(exemplo_etl)["pipelines"][0])
    pid = reg["pipeline"]["id"]
    assert (
        client.post(
            "/schedules", json={"pipeline": "etl_vendas", "cron": "30 8 * * *", "timezone": "UTC"}
        ).status_code
        == 201
    )
    run = run_and_wait(client, "etl_vendas")
    run_dir = live_server.settings.runs_dir / run["id"]
    assert run_dir.is_dir()

    assert client.delete("/pipelines/etl_vendas").status_code == 204
    assert client.get("/pipelines/etl_vendas").status_code == 404
    assert client.get(f"/runs/{run['id']}").status_code == 404
    assert client.get("/schedules").json() == []
    assert not run_dir.exists()
    # o arquivo .py fica onde estava, e registrar de novo traz a pipeline de volta, do zero
    assert exemplo_etl.is_file()
    again = register_ir(client, discover(exemplo_etl)["pipelines"][0])
    assert again["created"] is True and again["version"]["number"] == 1 and again["pipeline"]["id"] != pid


def test_delete_pipeline_refused_while_a_run_is_active(client):
    ir = inline_pipeline("demorada", [("dorme", "step", SLEEP.format(name="dorme", secs=20), {})])
    register_ir(client, ir)
    run_id = client.post("/runs", json={"pipeline": "demorada"}).json()["id"]
    deadline = time.time() + 30
    while client.get(f"/runs/{run_id}").json()["state"] != "RUNNING":
        assert time.time() < deadline
        time.sleep(0.1)

    r = client.delete("/pipelines/demorada")
    assert r.status_code == 409, r.text
    body = r.json()["error"]
    assert body["code"] == "pipeline_busy" and "Cancele ou espere terminar" in body["message"]
    assert client.get("/pipelines/demorada").status_code == 200

    assert client.post(f"/runs/{run_id}:cancel").status_code == 202
    wait_run(client, run_id)
    assert client.delete("/pipelines/demorada").status_code == 204


def test_run_of_a_moved_pipeline_fails_before_starting_with_a_clear_message(client, tmp_path):
    """Antes: 'erro interno do engine; veja server.log' (NotADirectoryError no Windows)."""
    folder = tmp_path / "projeto"
    folder.mkdir()
    source = folder / "mudou_de_pasta.py"
    source.write_text(MODULE, encoding="utf-8")
    register_ir(client, discover(source)["pipelines"][0])
    assert run_and_wait(client, "mudou_de_pasta")["state"] == "SUCCESS"

    folder.rename(tmp_path / "projeto-novo")
    run = run_and_wait(client, "mudou_de_pasta")
    assert run["state"] == "FAILED"
    assert run["error"].startswith("o run não começou: o arquivo da pipeline não foi encontrado")
    assert str(source) in run["error"] and "pipeorc register" in run["error"]
    assert {t["state"] for t in run["tasks"]} == {"SKIPPED"}
    assert {t["error"] for t in run["tasks"]} == {"o run não começou (motivo no run)"}
    assert "erro interno" not in run["error"]

    # registrar no caminho novo resolve
    moved = tmp_path / "projeto-novo" / "mudou_de_pasta.py"
    register_ir(client, discover(moved)["pipelines"][0])
    assert run_and_wait(client, "mudou_de_pasta")["state"] == "SUCCESS"


def test_cli_delete_asks_for_confirmation(live_server, client, exemplo_etl, monkeypatch):
    monkeypatch.setenv("PIPEORC_HOME", str(live_server.home))
    monkeypatch.setenv("PIPEORC_PORT", str(live_server.settings.port))
    register_ir(client, discover(exemplo_etl)["pipelines"][0])
    run_and_wait(client, "etl_vendas")
    runner = CliRunner()

    no = runner.invoke(app, ["delete", "etl_vendas"], input="n\n", env={"COLUMNS": "220"})
    assert no.exit_code == 1 and "Nada foi excluído" in no.output
    assert client.get("/pipelines/etl_vendas").status_code == 200

    yes = runner.invoke(app, ["delete", "etl_vendas"], input="y\n", env={"COLUMNS": "220"})
    assert yes.exit_code == 0, yes.output
    assert "Pipeline 'etl_vendas' excluída" in yes.output
    assert client.get("/pipelines/etl_vendas").status_code == 404

    missing = runner.invoke(app, ["delete", "etl_vendas", "--yes"], env={"COLUMNS": "220"})
    assert missing.exit_code != 0 and "não encontrada" in missing.output
