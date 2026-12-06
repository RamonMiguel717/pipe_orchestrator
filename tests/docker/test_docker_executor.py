"""S1-02 — passo Docker: /work (rw), runner em /opt/pipeorc (ro), projeto em /work/project (ro)."""

from __future__ import annotations

import json
import pathlib
import textwrap

import pytest

from pipeorc.sdk.discovery import discover
from tests.docker.conftest import PY_IMAGE, LogSink, make_ctx
from tests.integration.conftest import register_ir, run_and_wait

pytestmark = pytest.mark.docker

PROBE = """
import json, os, sys
def probe():
    import pipeorc
    info = {
        "cwd": os.getcwd(),
        "workdir": os.environ.get("PIPEORC_WORKDIR"),
        "pythonpath": os.environ.get("PYTHONPATH"),
        "pipeorc": pipeorc.__file__,
        "python": sys.version.split()[0],
    }
    open("/work/artifacts/escrito.txt", "w").write("ok")
    try:
        open("/opt/pipeorc/pipeorc/novo.txt", "w")
        info["pkg_writable"] = True
    except OSError:
        info["pkg_writable"] = False
    print("dentro do contêiner", flush=True)
    return info
"""


async def test_inline_step_runs_in_container(tmp_path, executor):
    ctx = make_ctx(tmp_path, PROBE, "probe")
    logs = LogSink()
    result = await executor.run(ctx, logs)
    assert result.ok, (result, logs.text)
    out = json.loads((ctx.workdir / "outputs.json").read_text(encoding="utf-8"))
    assert out["workdir"] == "/work"
    assert out["pythonpath"] == "/opt/pipeorc"
    assert out["pipeorc"].startswith("/opt/pipeorc/pipeorc/")
    assert out["python"].startswith("3.12")
    assert out["pkg_writable"] is False, "o pacote montado deve ser somente leitura"
    assert (ctx.workdir / "artifacts" / "escrito.txt").read_text() == "ok", "/work é leitura e escrita"
    assert "dentro do contêiner" in logs.text
    assert "Iniciando o contêiner" in logs.lines[0]


PROJECT_CODE = """
import os
from pipeorc import pipeline, step


class Lote:
    def __init__(self, itens):
        self.itens = itens


@step
def gerar():
    return [1, 2, 3]


@step(docker="python:3.12-slim")
def no_container(numeros):
    import helper  # módulo irmão: o projeto inteiro está montado
    try:
        open("/work/project/tentativa.txt", "w")
        escreveu = True
    except OSError:
        escreveu = False
    return {"soma": helper.somar(numeros), "cwd": os.getcwd(), "escreveu_no_projeto": escreveu}


@step(docker="python:3.12-slim")
def objeto(numeros):
    return Lote(numeros)  # não serializável em JSON: vira artefato pickle


@step
def no_local(resultado, lote):
    return {"soma": resultado["soma"], "itens": lote.itens}


@pipeline
def mista():
    numeros = gerar()
    resultado = no_container(numeros)
    lote = objeto(numeros)
    no_local(resultado, lote)
"""


def write_project(folder: pathlib.Path) -> pathlib.Path:
    folder.mkdir(parents=True)
    (folder / "helper.py").write_text("def somar(xs):\n    return sum(xs)\n", encoding="utf-8")
    path = folder / "mista.py"
    path.write_text(textwrap.dedent(PROJECT_CODE), encoding="utf-8")
    return path


def test_module_step_local_docker_local(tmp_path, client, live_server):
    path = write_project(tmp_path / "projeto")
    register_ir(client, discover(path)["pipelines"][0])
    run = run_and_wait(client, "mista", timeout=180)
    assert run["state"] == "SUCCESS", run
    tasks = {t["task_id"]: t for t in client.get(f"/runs/{run['id']}/tasks").json()}
    assert tasks["no_container"]["attempts"][-1]["executor"] == "docker"
    assert tasks["no_local"]["attempts"][-1]["executor"] == "local"
    run_dir = live_server.home / "runs" / run["id"]

    def out(task: str):
        return json.loads((run_dir / task / "attempt-1" / "outputs.json").read_text(encoding="utf-8"))

    assert out("no_container") == {"soma": 6, "cwd": "/work/project", "escreveu_no_projeto": False}
    assert out("objeto")["$artifact"] == "objeto/attempt-1/artifacts/output.pkl"
    assert out("no_local") == {"soma": 6, "itens": [1, 2, 3]}, "artefato do contêiner lido no Local"
    assert not (path.parent / "tentativa.txt").exists()
    assert PY_IMAGE
