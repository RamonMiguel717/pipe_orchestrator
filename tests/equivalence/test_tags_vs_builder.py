"""S0-10 — a pipeline de referência via TAGS e via BLOCOS gera IR semanticamente idêntica."""

from __future__ import annotations

from pipeorc.ir import PipelineIR
from pipeorc.sdk.discovery import discover
from tests.helpers.builder import build_etl_vendas_by_blocks, semantic_view


def test_etl_vendas_tags_equals_blocks(exemplo_etl):
    ir_tags = PipelineIR.model_validate(discover(exemplo_etl)["pipelines"][0])
    ir_blocks = build_etl_vendas_by_blocks()

    assert semantic_view(ir_tags) == semantic_view(ir_blocks)

    kinds_tags = {t.code.kind for t in ir_tags.tasks if t.code}
    kinds_blocks = {t.code.kind for t in ir_blocks.tasks if t.code}
    assert kinds_tags == {"module"} and kinds_blocks == {"inline"}
    assert ir_tags.pipeline.source.kind == "tags" and ir_blocks.pipeline.source.kind == "builder"


def test_reference_graph_shape(exemplo_etl):
    ir = PipelineIR.model_validate(discover(exemplo_etl)["pipelines"][0])
    byid = {t.id: t for t in ir.tasks}
    assert byid["extrair_vendas"].after == [] and byid["extrair_clientes"].after == []
    assert byid["validar"].inputs == {"vendas": "extrair_vendas"} and byid["validar"].after == []
    assert byid["transformar"].inputs == {"vendas": "extrair_vendas", "clientes": "extrair_clientes"}
    assert byid["transformar"].after == ["validar"]
    assert byid["carregar"].inputs == {"resumo": "transformar"} and byid["carregar"].after == []
    assert byid["carregar"].params == {"tabela": "${param:tabela}"} and byid["carregar"].timeout_s == 300
    assert byid["notificar"].after == ["carregar"] and byid["notificar"].inputs == {}
    assert ir.pipeline.params == {"tabela": "vendas_resumo_diario"}
    assert ir.pipeline.schedule.cron == "0 6 * * *"
