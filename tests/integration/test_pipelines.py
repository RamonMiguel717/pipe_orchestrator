"""S0-21 / S0-22 — registro com versões imutáveis por hash e rotas de leitura."""

from __future__ import annotations

import copy

import yaml

from pipeorc.ir import PipelineIR, canonical_json
from pipeorc.sdk.discovery import discover
from tests.integration.conftest import register_example, register_ir


def test_register_dedups_by_hash_and_versions_changes(client, exemplo_etl):
    ir = discover(exemplo_etl)["pipelines"][0]
    first = register_ir(client, ir)
    assert first["created"] is True and first["version"]["number"] == 1
    assert first["pipeline"]["name"] == "etl_vendas" and first["pipeline"]["latest_version"] == 1
    assert {t["id"] for t in first["tasks"]} == {
        "extrair_vendas",
        "extrair_clientes",
        "validar",
        "transformar",
        "carregar",
        "notificar",
    }
    assert first["diff"] is None

    again = register_ir(client, ir)
    assert again["created"] is False and again["version"]["number"] == 1

    changed = copy.deepcopy(ir)
    for t in changed["tasks"]:
        if t["id"] == "extrair_vendas":
            t["retries"] = 5
    third = register_ir(client, changed)
    assert third["created"] is True and third["version"]["number"] == 2
    assert third["diff"] == {"added": [], "removed": [], "changed": ["extrair_vendas"]}

    versions = client.get("/pipelines/etl_vendas/versions").json()
    assert [v["number"] for v in versions] == [1, 2] and versions[0]["task_count"] == 6


def test_read_routes(client, exemplo_etl):
    reg = register_example(client, exemplo_etl)
    pid = reg["pipeline"]["id"]

    listed = client.get("/pipelines").json()
    assert [p["name"] for p in listed] == ["etl_vendas"]
    assert listed[0]["schedule"] == "0 6 * * *" and listed[0]["params"] == {"tabela": "vendas_resumo_diario"}

    by_name = client.get("/pipelines/etl_vendas").json()
    by_id = client.get(f"/pipelines/{pid}").json()
    assert by_name == by_id

    v1 = client.get("/pipelines/etl_vendas/versions/1").json()
    ir = PipelineIR.model_validate(v1)
    assert canonical_json(ir) == canonical_json(
        PipelineIR.model_validate(discover(exemplo_etl)["pipelines"][0])
    )
    assert client.get("/pipelines/etl_vendas/versions/9").status_code == 404

    y = client.get("/pipelines/etl_vendas/export", params={"format": "yaml"})
    assert y.status_code == 200 and y.headers["content-type"].startswith("application/yaml")
    assert yaml.safe_load(y.text)["pipeline"]["name"] == "etl_vendas"
    j = client.get("/pipelines/etl_vendas/export", params={"format": "json"}).json()
    assert j["pipeline"]["name"] == "etl_vendas"
    assert client.get("/pipelines/etl_vendas/export", params={"format": "xml"}).status_code == 422


def test_delete_pipeline(client, exemplo_etl):
    register_example(client, exemplo_etl)
    assert client.delete("/pipelines/etl_vendas").status_code == 204
    assert client.get("/pipelines/etl_vendas").status_code == 404
    assert client.get("/pipelines").json() == []
