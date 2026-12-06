"""Exemplo da Sprint 1 (DoR-4): `exemplos/etl_docker.py` de ponta a ponta com Local, Docker e container."""

from __future__ import annotations

import pytest

from pipeorc.sdk.discovery import discover
from tests.conftest import EXEMPLOS
from tests.integration.conftest import register_ir, run_and_wait

pytestmark = pytest.mark.docker


def test_etl_docker_example(client):
    assert client.put(
        "/secrets/DB_URL", json={"value": "postgres://demo:segredo-demo@banco/vendas"}
    ).status_code in (
        200,
        201,
    )
    register_ir(client, discover(EXEMPLOS / "etl_docker.py")["pipelines"][0])
    run = run_and_wait(client, "etl_docker", timeout=240)
    assert run["state"] == "SUCCESS", run
    tasks = {t["task_id"]: t for t in client.get(f"/runs/{run['id']}/tasks").json()}
    assert {k: v["attempts"][-1]["executor"] for k, v in tasks.items()} == {
        "extrair_vendas": "local",
        "validar": "local",
        "resumir": "local",
        "carregar": "docker",
        "arquivar": "docker",
    }
    carregar = client.get(f"/runs/{run['id']}/tasks/carregar/attempts/1/logs").text
    assert "rodando no contêiner: Python 3.12" in carregar and "(Linux)" in carregar
    assert "conectando em ***" in carregar and "segredo-demo" not in carregar
    arquivar = client.get(f"/runs/{run['id']}/tasks/arquivar/attempts/1/logs").text
    assert "arquivando o resumo" in arquivar and '"gravado": {"gravado": 350.5, "lojas": 3}' in arquivar
