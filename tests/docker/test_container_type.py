"""S1-10 — tipo `container`: roda `params.command` na imagem, sem código Python; código de saída → estado."""

from __future__ import annotations

import json
import textwrap

import pytest

from pipeorc.sdk.discovery import discover
from pipeorc.server.executors.docker import container_command
from tests.docker.conftest import ALPINE, LogSink, make_ctx
from tests.integration.conftest import register_ir, run_and_wait

pytestmark = pytest.mark.docker


async def test_text_command_runs_like_a_terminal(tmp_path, executor):
    cmd = "echo abc | tr a-z A-Z; cat /work/inputs.json; echo '{\"ok\": true}' > /work/outputs.json"
    ctx = make_ctx(
        tmp_path, None, "sh", image=ALPINE, task_type="container", params={"command": cmd}, inputs={"x": 1}
    )
    logs = LogSink()
    result = await executor.run(ctx, logs)
    assert result.ok, logs.text
    assert "ABC" in logs.lines and '{"x": 1}' in logs.lines
    assert json.loads((ctx.workdir / "outputs.json").read_text()) == {"ok": True}


async def test_list_command_and_exit_code(tmp_path, executor):
    ok = make_ctx(
        tmp_path / "a",
        None,
        "lista",
        image=ALPINE,
        task_type="container",
        params={"command": ["echo", "oi; não é shell"]},
    )
    logs = LogSink()
    assert (await executor.run(ok, logs)).ok
    assert "oi; não é shell" in logs.lines
    bad = make_ctx(
        tmp_path / "b", None, "sai", image=ALPINE, task_type="container", params={"command": "exit 3"}
    )
    result = await executor.run(bad, LogSink())
    assert result.exit_code == 3 and not result.ok


def test_command_rules():
    assert container_command("echo $HOME | wc", "t") == ["sh", "-c", "echo $HOME | wc"]
    assert container_command(["ls", "-l"], "t") == ["ls", "-l"]
    for bad in (None, "", [], [1], {"a": 1}):
        with pytest.raises(ValueError, match="precisa de um comando"):
            container_command(bad, "t")
    with pytest.raises(ValueError, match="segredos chegam só por variável"):
        container_command("psql ${secret:DB}", "t")


CODE = """
from pipeorc import container, pipeline, step


@step
def gerar():
    return {"linhas": 3}


@container(image="alpine:3.20", command="echo arquivando; cat /work/inputs.json")
def arquivar(dados): ...


@container(image="alpine:3.20", command="echo falhou; exit 4")
def quebrado(): ...


@pipeline
def com_container():
    arquivar(gerar())
    quebrado()
"""


def test_container_tag_end_to_end(tmp_path, client, live_server):
    path = tmp_path / "proj" / "com_container.py"
    path.parent.mkdir()
    path.write_text(textwrap.dedent(CODE), encoding="utf-8")
    register_ir(client, discover(path)["pipelines"][0])
    run = run_and_wait(client, "com_container", timeout=180)
    assert run["state"] == "FAILED"
    tasks = {t["task_id"]: t for t in client.get(f"/runs/{run['id']}/tasks").json()}
    assert tasks["arquivar"]["state"] == "SUCCESS"
    assert tasks["quebrado"]["state"] == "FAILED"
    assert tasks["quebrado"]["error"] == "a tarefa terminou com código de saída 4"
    logs = client.get(f"/runs/{run['id']}/tasks/arquivar/attempts/1/logs").text
    assert "arquivando" in logs and '{"dados": {"linhas": 3}}' in logs
