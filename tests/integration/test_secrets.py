"""Segredos ponta a ponta (S2-11 a S2-14)."""

from __future__ import annotations

import json
import pathlib
import textwrap

from pipeorc.sdk.discovery import discover
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

VALUE = "postgres://usuario:Sup3rS3cr3t@banco:5432/vendas"


def _tasks(run: dict) -> dict:
    return {t["task_id"]: t for t in run["tasks"]}


def test_secret_crud_and_encryption_at_rest(client, live_server):
    r = client.put("/secrets/DB_URL", json={"value": VALUE})
    assert r.status_code == 201 and r.json()["name"] == "DB_URL" and "value" not in r.json()
    assert client.put("/secrets/DB_URL", json={"value": VALUE}).status_code == 200  # atualização
    listed = client.get("/secrets").json()
    assert [s["name"] for s in listed] == ["DB_URL"] and all("value" not in s for s in listed)
    assert VALUE.encode() not in (live_server.home / "pipeorc.db").read_bytes()
    wal = live_server.home / "pipeorc.db-wal"
    assert not wal.exists() or VALUE.encode() not in wal.read_bytes()
    assert (live_server.home / "secret.key").exists()

    bad = client.put("/secrets/com-hifen", json={"value": "x"})
    assert bad.status_code == 422 and "Nome de segredo inválido" in bad.json()["error"]["message"]
    assert client.put("/secrets/VAZIO", json={"value": ""}).status_code == 422
    assert client.delete("/secrets/DB_URL").status_code == 204
    assert client.delete("/secrets/DB_URL").status_code == 404
    assert client.get("/secrets").json() == []


def test_secret_reaches_task_only_by_env_and_is_masked(client, live_server):
    client.put("/secrets/DB_URL", json={"value": VALUE})
    source = "def usa(url):\n    print('conectando em', url, flush=True)\n    return len(url)\n"
    ir = inline_pipeline("com_segredo", [("usa", "load", source, {"params": {"url": "${secret:DB_URL}"}})])
    register_ir(client, ir)
    run = run_and_wait(client, "com_segredo")
    assert run["state"] == "SUCCESS", run
    wd = pathlib.Path(live_server.home) / "runs" / run["id"] / "usa" / "attempt-1"
    assert json.loads((wd / "outputs.json").read_text()) == len(VALUE)  # a tarefa recebeu o valor real

    task_json = (wd / "task.json").read_text(encoding="utf-8")
    assert VALUE not in task_json and '"$secret": "DB_URL"' in task_json
    assert VALUE not in (wd / "inputs.json").read_text(encoding="utf-8")

    log_api = client.get(f"/runs/{run['id']}/tasks/usa/attempts/1/logs").text
    assert "conectando em ***" in log_api and VALUE not in log_api
    assert VALUE not in (wd / "log.txt").read_text(encoding="utf-8")
    for path in (f"/runs/{run['id']}", "/pipelines/com_segredo/versions/1", "/pipelines/com_segredo/export"):
        assert VALUE not in client.get(path).text


def test_secret_in_the_exception_is_masked_in_the_task_error(client, live_server):
    """O erro do passo vem da exceção (achado da demonstração G4) e não pode mostrar o segredo."""
    client.put("/secrets/DB_URL", json={"value": VALUE})
    source = "def usa(url):\n    raise ConnectionError(f'sem conexão com {url}')\n"
    ir = inline_pipeline(
        "erro_com_segredo", [("usa", "load", source, {"params": {"url": "${secret:DB_URL}"}})]
    )
    register_ir(client, ir)
    run = run_and_wait(client, "erro_com_segredo")
    error = _tasks(run)["usa"]["error"]
    assert error == "ConnectionError: sem conexão com ***", error
    assert VALUE not in client.get(f"/runs/{run['id']}").text
    wd = pathlib.Path(live_server.home) / "runs" / run["id"] / "usa" / "attempt-1"
    assert not (wd / "error.txt").exists()  # o servidor apaga depois de ler: o texto cru tinha o segredo
    assert all(
        VALUE not in p.read_text(encoding="utf-8", errors="replace") for p in wd.rglob("*") if p.is_file()
    )


def test_missing_secret_fails_before_start(client):
    ir = inline_pipeline(
        "sem_segredo",
        [
            (
                "usa",
                "step",
                "def usa(token):\n    return token\n",
                {"params": {"token": "${secret:NAO_EXISTE}"}},
            ),
            ("outra", "step", "def outra():\n    return 1\n", {}),
        ],
    )
    register_ir(client, ir)
    run = run_and_wait(client, "sem_segredo")
    assert run["state"] == "FAILED" and "NAO_EXISTE" in run["error"] and "não começou" in run["error"]
    tk = _tasks(run)
    assert all(t["state"] == "SKIPPED" and t["attempts"] == [] for t in tk.values())


def test_secret_helper_from_tags(client, tmp_path):
    client.put("/secrets/API_TOKEN", json={"value": "tok-abcdef-123456"})
    mod = tmp_path / "com_tags.py"
    mod.write_text(
        textwrap.dedent(
            """
            from pipeorc import pipeline, secret, step

            @step
            def chama(token):
                print("usando", token)
                return token[-3:]

            @pipeline
            def integra():
                chama(secret("API_TOKEN"))
            """
        ),
        encoding="utf-8",
    )
    ir = discover(mod)["pipelines"][0]
    assert ir["tasks"][0]["params"] == {"token": "${secret:API_TOKEN}"}
    register_ir(client, ir)
    run = run_and_wait(client, "integra")
    assert run["state"] == "SUCCESS"
    logs = client.get(f"/runs/{run['id']}/tasks/chama/attempts/1/logs").text
    assert "usando ***" in logs and "tok-abcdef" not in logs
