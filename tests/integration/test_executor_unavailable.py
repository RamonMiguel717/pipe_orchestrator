"""S1-11 — executor indisponível: o run falha ANTES de iniciar, com a mensagem do doctor; nada roda."""

from __future__ import annotations

import pytest

from pipeorc.server.executors import DockerExecutor, ExecutorHealth
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

PARADO = "Docker Desktop está instalado mas não está em execução. Abra-o e tente de novo."


@pytest.fixture
def docker_parado(monkeypatch):
    monkeypatch.setattr(
        DockerExecutor, "_health_sync", lambda self: ExecutorHealth("docker", "not_running", PARADO, {})
    )


def test_run_fails_before_start_when_docker_is_down(docker_parado, client, tmp_path):
    marker = tmp_path / "rodou.txt"
    local_src = f"def local():\n    open(r'{marker}', 'w').write('x')\n"
    ir = inline_pipeline(
        "mista",
        [
            ("local", "step", local_src, {}),
            (
                "no_docker",
                "step",
                "def no_docker():\n    return 1\n",
                {"executor": {"kind": "docker", "image": "python:3.12-slim"}},
            ),
        ],
    )
    register_ir(client, ir)
    run = run_and_wait(client, "mista")
    assert run["state"] == "FAILED"
    assert run["error"] == f"o run não começou: executor docker indisponível. {PARADO}"
    assert run["started_at"] is None
    tasks = client.get(f"/runs/{run['id']}/tasks").json()
    assert {t["state"] for t in tasks} == {"SKIPPED"}
    # P-1: o motivo completo aparece uma vez, no run; cada passo diz só que o run não começou
    assert {t["error"] for t in tasks} == {"o run não começou (motivo no run)"}
    assert all(t["attempts"] == [] for t in tasks), "nenhum passo pode ter começado"
    assert not marker.exists(), "o passo Local do mesmo run não pode rodar"


def test_local_only_pipeline_runs_with_docker_down(docker_parado, client):
    register_ir(client, inline_pipeline("so_local", [("a", "step", "def a():\n    return 1\n", {})]))
    assert run_and_wait(client, "so_local")["state"] == "SUCCESS"
