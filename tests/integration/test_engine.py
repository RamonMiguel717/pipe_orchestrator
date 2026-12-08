"""S0-29 / S0-30 / S0-31 / S0-32 / S0-33 — engine, estados, isolamento e diretório de trabalho."""

from __future__ import annotations

import json
import os
import pathlib
from datetime import datetime

from tests.integration.conftest import inline_pipeline, register_example, register_ir, run_and_wait


def _ts(s: str | None) -> datetime:
    assert s is not None
    return datetime.fromisoformat(s.rstrip("Z"))


def _tasks(run: dict) -> dict:
    return {t["task_id"]: t for t in run["tasks"]}


SLEEPER = "import time\ndef {name}():\n    time.sleep(1.0)\n    return '{name}'\n"


def test_dag_order_and_parallelism(client):
    ir = inline_pipeline(
        "dag",
        [
            ("a", "extract", SLEEPER.format(name="a"), {}),
            ("b", "extract", SLEEPER.format(name="b"), {}),
            ("t", "test", "def t(x):\n    assert x == 'a'\n", {"inputs": {"x": "a"}}),
            (
                "c",
                "step",
                "def c(x, y):\n    return x + y\n",
                {"inputs": {"x": "a", "y": "b"}, "after": ["t"]},
            ),
            ("d", "notify", "def d():\n    return 'fim'\n", {"after": ["c"]}),
        ],
    )
    register_ir(client, ir)
    run = run_and_wait(client, "dag")
    assert run["state"] == "SUCCESS", run
    tk = _tasks(run)
    att = {k: v["attempts"][0] for k, v in tk.items()}
    # a e b em paralelo: janelas sobrepostas
    assert _ts(att["a"]["started_at"]) < _ts(att["b"]["finished_at"]) and _ts(att["b"]["started_at"]) < _ts(
        att["a"]["finished_at"]
    )
    # dependentes só depois do SUCCESS dos anteriores
    assert _ts(att["t"]["started_at"]) >= _ts(att["a"]["finished_at"])
    assert _ts(att["c"]["started_at"]) >= max(_ts(att["t"]["finished_at"]), _ts(att["b"]["finished_at"]))
    assert _ts(att["d"]["started_at"]) >= _ts(att["c"]["finished_at"])
    # despacho sem demora: cada passo começa logo que o último de que depende termina. O tempo total do
    # run não serve de medida: com a cobertura medindo os subprocessos e a máquina carregada, o mesmo
    # run vai de 2,6 s a 12 s, e os intervalos de despacho seguem abaixo de 1 s (Sprint 4, C-29)
    gaps = {
        "t": _ts(att["t"]["started_at"]) - _ts(att["a"]["finished_at"]),
        "c": _ts(att["c"]["started_at"]) - max(_ts(att["t"]["finished_at"]), _ts(att["b"]["finished_at"])),
        "d": _ts(att["d"]["started_at"]) - _ts(att["c"]["finished_at"]),
        "fim do run": _ts(run["finished_at"]) - _ts(att["d"]["finished_at"]),
    }
    slow = {k: v.total_seconds() for k, v in gaps.items() if v.total_seconds() >= 3}
    assert not slow, slow


def test_failure_skips_dependents_and_keeps_independents(client):
    ir = inline_pipeline(
        "falha",
        [
            ("a", "extract", "def a():\n    return [1]\n", {}),
            ("t", "test", "def t(x):\n    raise AssertionError('valor negativo')\n", {"inputs": {"x": "a"}}),
            ("c", "step", "def c(x):\n    return x\n", {"inputs": {"x": "a"}, "after": ["t"]}),
            ("d", "load", "def d(y):\n    return y\n", {"inputs": {"y": "c"}}),
            ("solto", "step", "def solto():\n    return 'independente'\n", {}),
        ],
    )
    register_ir(client, ir)
    run = run_and_wait(client, "falha")
    tk = _tasks(run)
    assert run["state"] == "FAILED" and "t" in run["error"]
    assert tk["a"]["state"] == "SUCCESS" and tk["solto"]["state"] == "SUCCESS"
    assert tk["t"]["state"] == "FAILED" and tk["t"]["attempts"][0]["exit_code"] == 1
    # o erro do passo é a exceção do código, não só o código de saída (achado da demonstração G4)
    assert tk["t"]["error"] == "AssertionError: valor negativo"
    assert tk["c"]["state"] == "SKIPPED" and "'t'" in tk["c"]["error"] and "FAILED" in tk["c"]["error"]
    assert tk["d"]["state"] == "SKIPPED" and "'c'" in tk["d"]["error"] and "SKIPPED" in tk["d"]["error"]
    assert tk["c"]["attempts"] == [] and tk["d"]["attempts"] == []
    logs = client.get(f"/runs/{run['id']}/tasks/t/attempts/1/logs").text
    assert "AssertionError: valor negativo" in logs


def test_user_code_never_runs_in_server_process(client, live_server):
    ir = inline_pipeline(
        "iso",
        [
            ("pid", "step", "import os\ndef pid():\n    return os.getpid()\n", {}),
            ("sai", "step", "import sys\ndef sai():\n    sys.exit(1)\n", {}),
        ],
    )
    register_ir(client, ir)
    run = run_and_wait(client, "iso")
    tk = _tasks(run)
    assert tk["pid"]["state"] == "SUCCESS"
    outputs_path = pathlib.Path(live_server.home) / "runs" / run["id"] / "pid" / "attempt-1" / "outputs.json"
    assert json.loads(outputs_path.read_text()) != os.getpid()
    assert tk["sai"]["state"] == "FAILED" and tk["sai"]["error"] == "a tarefa chamou sys.exit(1)"
    assert client.get("/health").status_code == 200
    assert run["state"] == "FAILED"


def test_states_timestamps_and_outputs(client, exemplo_etl):
    register_example(client, exemplo_etl)
    run = run_and_wait(client, "etl_vendas")
    assert run["state"] == "SUCCESS" and run["started_at"] and run["finished_at"] and run["error"] is None
    for t in run["tasks"]:
        assert t["state"] == "SUCCESS" and t["current_attempt"] == 1 and t["max_attempts"] in (1, 3)
        att = t["attempts"][0]
        assert (
            att["state"] == "SUCCESS" and att["exit_code"] == 0 and att["started_at"] and att["finished_at"]
        )
    assert _tasks(run)["extrair_vendas"]["max_attempts"] == 3


def test_workdir_layout_and_inputs(client, exemplo_etl, live_server):
    register_example(client, exemplo_etl)
    run = run_and_wait(client, "etl_vendas", params={"tabela": "tabela_teste"})
    assert run["state"] == "SUCCESS"
    run_dir = pathlib.Path(live_server.home) / "runs" / run["id"]
    wd = run_dir / "transformar" / "attempt-1"
    assert {p.name for p in wd.iterdir()} >= {
        "task.json",
        "inputs.json",
        "outputs.json",
        "log.txt",
        "artifacts",
    }
    inputs = json.loads((wd / "inputs.json").read_text(encoding="utf-8"))
    assert inputs["vendas"] == [{"id": 1, "valor": 100.0}, {"id": 2, "valor": 250.5}]
    assert inputs["clientes"] == {"1": "Ana", "2": "Bruno"}
    task = json.loads((wd / "task.json").read_text(encoding="utf-8"))
    assert task["code"]["kind"] == "module" and task["code"]["callable"] == "transformar"
    assert json.loads((wd / "outputs.json").read_text()) == {"total": 350.5, "clientes": 2}

    carregar = json.loads((run_dir / "carregar" / "attempt-1" / "task.json").read_text(encoding="utf-8"))
    assert carregar["params"] == {"tabela": "tabela_teste"}  # S0-15: --param sobrescreve o padrão
    assert "tabela_teste" in (run_dir / "carregar" / "attempt-1" / "log.txt").read_text(encoding="utf-8")


def test_pipeline_params_default_and_unknown(client, exemplo_etl, live_server):
    register_example(client, exemplo_etl)
    run = run_and_wait(client, "etl_vendas")
    carregar = json.loads(
        (
            pathlib.Path(live_server.home) / "runs" / run["id"] / "carregar" / "attempt-1" / "task.json"
        ).read_text()
    )
    assert carregar["params"] == {"tabela": "vendas_resumo_diario"}
    r = client.post("/runs", json={"pipeline": "etl_vendas", "params": {"nao_existe": 1}})
    assert (
        r.status_code == 422
        and "nao_existe" in r.json()["error"]["message"]
        and "tabela" in r.json()["error"]["message"]
    )


def test_retries_create_new_attempts(client):
    ir = inline_pipeline(
        "retry",
        [
            (
                "instavel",
                "step",
                "import os, pathlib\ndef instavel():\n"
                "    marker = pathlib.Path(os.environ['PIPEORC_WORKDIR']).parent / 'tentativas.txt'\n"
                "    n = int(marker.read_text()) if marker.exists() else 0\n"
                "    marker.write_text(str(n + 1))\n"
                "    if n < 2:\n        raise RuntimeError(f'falha {n}')\n"
                "    return n\n",
                {"retries": 2},
            )
        ],
    )
    register_ir(client, ir)
    run = run_and_wait(client, "retry")
    tk = _tasks(run)["instavel"]
    assert run["state"] == "SUCCESS" and tk["state"] == "SUCCESS"
    assert [a["state"] for a in tk["attempts"]] == ["FAILED", "FAILED", "SUCCESS"] and tk[
        "current_attempt"
    ] == 3
