"""S0-06 — JSON Schema gerado dos modelos; IRs de referência validam."""

from __future__ import annotations

import json

import pytest

from pipeorc.ir import PipelineIR
from pipeorc.sdk.discovery import discover
from tests.helpers.builder import build_etl_vendas_by_blocks

jsonschema = pytest.importorskip("jsonschema", reason="jsonschema é usado só para validar o schema gerado")


def test_schema_has_metadata_and_validates_reference_irs(exemplo_etl):
    schema = PipelineIR.json_schema()
    assert schema["$schema"].endswith("2020-12/schema")
    assert schema["$id"] == "pipeorc/ir/0.1"
    validator = jsonschema.Draft202012Validator(schema)

    ir_tags = discover(exemplo_etl)["pipelines"][0]
    ir_blocks = build_etl_vendas_by_blocks().model_dump(mode="json")
    for ir in (ir_tags, ir_blocks):
        errors = list(validator.iter_errors(ir))
        assert not errors, [e.message for e in errors]


def test_schema_rejects_broken_ir(exemplo_etl):
    schema = PipelineIR.json_schema()
    validator = jsonschema.Draft202012Validator(schema)
    ir = discover(exemplo_etl)["pipelines"][0]
    ir["tasks"][0]["type"] = "extrair"
    ir["tasks"][1]["executor"] = {"kind": "docker"}
    assert len(list(validator.iter_errors(ir))) >= 2


def test_schema_is_json_serializable():
    json.dumps(PipelineIR.json_schema())
