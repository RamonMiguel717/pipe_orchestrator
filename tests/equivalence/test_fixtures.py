"""S3-12 — equivalência ampliada: três pipelines de referência criadas por tags e pelo construtor geram
IR semanticamente idêntica (DoR-11).

A forma esperada fica em `fixtures/<nome>.semantic.json` e é a mesma que o teste da interface
(`web/tests/builderEquivalence.test.ts`) confere para o construtor de verdade, montado com as ações da
tela. Assim os três caminhos (tags, construtor simulado em Python e construtor da interface) batem com
o mesmo arquivo.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from pipeorc.ir import PipelineIR
from pipeorc.ir.inline import check_inline
from pipeorc.sdk.discovery import discover
from tests.helpers.builder import (
    build_fan_out_in_by_blocks,
    build_linear_by_blocks,
    build_portao_wait_for_by_blocks,
    semantic_view,
)

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
BUILDERS = {
    "linear": build_linear_by_blocks,
    "fan_out_in": build_fan_out_in_by_blocks,
    "portao_wait_for": build_portao_wait_for_by_blocks,
}


def _expected(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.semantic.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(BUILDERS))
def test_tags_and_blocks_give_the_same_ir(name: str):
    ir_tags = PipelineIR.model_validate(discover(FIXTURES / f"{name}.py")["pipelines"][0])
    ir_blocks = BUILDERS[name]()

    assert semantic_view(ir_tags) == _expected(name), (
        "a forma esperada mudou: confira o arquivo .semantic.json"
    )
    assert semantic_view(ir_blocks) == semantic_view(ir_tags)

    assert ir_tags.pipeline.source.kind == "tags" and ir_blocks.pipeline.source.kind == "builder"
    assert {t.code.kind for t in ir_tags.tasks if t.code} == {"module"}
    assert {t.code.kind for t in ir_blocks.tasks if t.code} == {"inline"}
    # o código inline dos blocos passa na mesma verificação do servidor (portas ligadas, sem *args)
    _, problems = check_inline(ir_blocks)
    assert problems == []


def test_reference_shapes():
    """O que cada referência exercita (para não virar três pipelines iguais por acidente)."""
    linear = {t["id"]: t for t in _expected("linear")["tasks"]}
    assert linear["somar"]["params"] == {"taxa": 0.2} and linear["gravar"]["timeout_s"] == 60

    fan = {t["id"]: t for t in _expected("fan_out_in")["tasks"]}
    assert [fan[n]["inputs"] for n in ("pares", "impares", "quadrados")] == [{"numeros": "origem"}] * 3
    assert len(fan["juntar"]["inputs"]) == 3
    assert _expected("fan_out_in")["pipeline"]["schedule"] == {"cron": "30 7 * * 1-5"}

    gate = {t["id"]: t for t in _expected("portao_wait_for")["tasks"]}
    assert gate["ordenar"]["after"] == ["conferir"]  # portão do @test
    assert gate["publicar"]["after"] == []  # a ordem já vem pelos dados (redução transitiva)
    assert gate["arquivar"]["after"] == ["publicar"] and gate["arquivar"]["type"] == "container"
    assert gate["avisar"]["after"] == ["arquivar"]  # wait_for=[feito, arquivo] reduzido
    assert gate["publicar"]["executor"] == {
        "kind": "docker",
        "image": "python:3.12-slim",
        "env": {"MODO": "teste"},
    }
