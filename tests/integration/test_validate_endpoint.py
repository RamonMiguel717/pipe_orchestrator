"""S3-07 — `POST /pipelines:validate` valida uma IR sem salvar; DoR-7 — nome em uso por outra origem."""

from __future__ import annotations

import copy

from pipeorc.sdk.discovery import discover
from tests.integration.conftest import inline_pipeline, register_ir

LINEAR = [
    ("ler", "extract", "def ler():\n    return [1, 2, 3]\n", {}),
    (
        "somar",
        "transform",
        "def somar(dados, fator=1):\n    return sum(dados) * fator\n",
        {"inputs": {"dados": "ler"}},
    ),
]


def test_validate_does_not_save_and_returns_ports(client):
    ir = inline_pipeline("construida", LINEAR)
    r = client.post("/pipelines:validate", json=ir)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["valid"] is True and body["message"] == "Pipeline válida."
    ports = {b["task_id"]: b["ports"] for b in body["blocks"]}
    assert ports == {
        "ler": [],
        "somar": [{"name": "dados", "has_default": False}, {"name": "fator", "has_default": True}],
    }
    assert body["current_version"] is None and body["would_change"] is True and body["diff"] is None
    assert client.get("/pipelines/construida").status_code == 404, "validar não salva"


def test_validate_reports_what_saving_would_change(client):
    ir = inline_pipeline("construida", LINEAR)
    register_ir(client, ir)
    same = client.post("/pipelines:validate", json=ir).json()
    assert same["current_version"] == 1 and same["would_change"] is False
    changed = copy.deepcopy(ir)
    changed["tasks"][1]["retries"] = 2
    body = client.post("/pipelines:validate", json=changed).json()
    assert body["would_change"] is True
    assert body["diff"] == {"added": [], "removed": [], "changed": ["somar"]}


def test_validate_uses_the_single_error_format(client):
    bad = inline_pipeline("ciclo", LINEAR)
    bad["tasks"][0]["after"] = ["somar"]  # ler depende de somar, que depende de ler
    r = client.post("/pipelines:validate", json=bad)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "ir_invalid" and error["details"]
    assert "ciclo" in error["details"][0]["message"].lower()

    unbound = inline_pipeline("sem_ligacao", LINEAR)
    unbound["tasks"][1]["inputs"] = {}
    error = client.post("/pipelines:validate", json=unbound).json()["error"]
    assert error["code"] == "ir_invalid"
    assert error["details"][0]["task"] == "somar"
    assert "'dados' não tem ligação" in error["details"][0]["message"]


def test_same_name_from_another_origin_is_refused(client, exemplo_etl):
    register_ir(client, discover(exemplo_etl)["pipelines"][0])
    builder = inline_pipeline("etl_vendas", LINEAR)
    for path in ("/pipelines:validate", "/pipelines:register"):
        r = client.post(path, json=builder)
        assert r.status_code == 409, r.text
        error = r.json()["error"]
        assert error["code"] == "pipeline_origin_conflict"
        assert "vinda de código" in error["message"] and "exclua a pipeline" in error["message"]
    # o inverso: código com o nome de uma pipeline do construtor
    register_ir(client, inline_pipeline("do_construtor", LINEAR))
    tags = discover(exemplo_etl)["pipelines"][0]
    tags["pipeline"]["name"] = "do_construtor"
    r = client.post("/pipelines:register", json=tags)
    assert r.status_code == 409 and "criada no construtor" in r.json()["error"]["message"]
    # excluir libera o nome para a outra origem
    assert client.delete("/pipelines/do_construtor").status_code == 204
    assert client.post("/pipelines:register", json=tags).status_code == 201
