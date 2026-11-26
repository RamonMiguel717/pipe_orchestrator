"""Simulação do caminho dos BLOCOS (Fluxo B) para os testes de equivalência (S0-10).

O construtor da interface (Sprint 3) produzirá exatamente estas chamadas.
"""

from __future__ import annotations

import copy
from typing import Any

from pipeorc.ir import PipelineIR, canonical_dict


class PipelineBuilder:
    def __init__(
        self, name: str, *, description: str = "", schedule: str | None = None, params: dict | None = None
    ):
        self.name, self.description, self.schedule = name, description, schedule
        self.params = dict(params or {})
        self.blocks: list[dict[str, Any]] = []

    def add_block(
        self,
        block_id: str,
        type: str,
        source: str = "",
        *,
        inputs: dict[str, str] | None = None,
        after: list[str] | None = None,
        retries: int = 0,
        timeout_s: int | None = None,
        executor: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> PipelineBuilder:
        block: dict[str, Any] = {
            "id": block_id,
            "type": type,
            "inputs": dict(inputs or {}),
            "after": list(after or []),
            "retries": retries,
            "timeout_s": timeout_s,
            "executor": executor or {"kind": "local"},
            "params": dict(params or {}),
            "code": None
            if type == "container"
            else {"kind": "inline", "language": "python", "source": source, "entrypoint": block_id},
        }
        self.blocks.append(block)
        return self

    def to_ir(self) -> PipelineIR:
        return PipelineIR.model_validate(
            {
                "ir_version": "0.1",
                "pipeline": {
                    "name": self.name,
                    "description": self.description,
                    "version": None,
                    "schedule": {"cron": self.schedule} if self.schedule else None,
                    "params": self.params,
                    "source": {"kind": "builder"},
                },
                "tasks": self.blocks,
            }
        )


def semantic_view(ir: PipelineIR) -> dict[str, Any]:
    """Remove o que legitimamente difere entre tags e blocos: referência de código e origem."""
    d = copy.deepcopy(canonical_dict(ir))
    d["pipeline"].pop("source", None)
    for t in d["tasks"]:
        t.pop("code", None)
    return d


def build_etl_vendas_by_blocks() -> PipelineIR:
    """A pipeline de referência `exemplos/etl_vendas.py`, montada por blocos."""
    b = PipelineBuilder(
        "etl_vendas",
        description="Extrai vendas e clientes, valida, transforma e carrega o resumo.",
        schedule="0 6 * * *",
        params={"tabela": "vendas_resumo_diario"},
    )
    b.add_block("extrair_vendas", "extract", "def extrair_vendas():\n    return []\n", retries=2)
    b.add_block("extrair_clientes", "extract", "def extrair_clientes():\n    return {}\n")
    b.add_block("validar", "test", "def validar(vendas):\n    pass\n", inputs={"vendas": "extrair_vendas"})
    b.add_block(
        "transformar",
        "step",
        "def transformar(vendas, clientes):\n    return {}\n",
        inputs={"vendas": "extrair_vendas", "clientes": "extrair_clientes"},
        after=["validar"],
    )
    b.add_block(
        "carregar",
        "load",
        "def carregar(resumo, tabela):\n    pass\n",
        inputs={"resumo": "transformar"},
        timeout_s=300,
        params={"tabela": "${param:tabela}"},
    )
    b.add_block("notificar", "notify", "def notificar():\n    pass\n", after=["carregar"])
    return b.to_ir()
