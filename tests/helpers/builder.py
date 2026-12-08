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
        wait: dict[str, int] | None = None,
        branch: dict[str, list[str]] | None = None,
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
        if wait is not None:
            block["wait"] = wait
        if branch is not None:
            block["branch"] = branch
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


# ----------------------------------------------------------------- S3-12: pipelines de referência
# As mesmas de tests/equivalence/fixtures/*.py, montadas bloco a bloco como no construtor. A interface
# faz o mesmo em web/tests/builderEquivalence.test.ts (com as ações do construtor de verdade).


def build_linear_by_blocks() -> PipelineIR:
    b = PipelineBuilder("linear", description="Lê os pedidos, soma com a taxa e grava o total.")
    b.add_block("ler_pedidos", "extract", "def ler_pedidos():\n    return []\n", retries=1)
    b.add_block(
        "somar",
        "transform",
        "def somar(pedidos, taxa=0.1):\n    return 0\n",
        inputs={"pedidos": "ler_pedidos"},
        params={"taxa": 0.2},
    )
    b.add_block(
        "gravar", "load", "def gravar(total):\n    return total\n", inputs={"total": "somar"}, timeout_s=60
    )
    return b.to_ir()


def build_fan_out_in_by_blocks() -> PipelineIR:
    b = PipelineBuilder(
        "fan_out_in",
        description="Um número vira três listas em paralelo, que são juntadas e salvas.",
        schedule="30 7 * * 1-5",
    )
    b.add_block("origem", "extract", "def origem():\n    return []\n")
    for name in ("pares", "impares", "quadrados"):
        b.add_block(
            name, "transform", f"def {name}(numeros):\n    return numeros\n", inputs={"numeros": "origem"}
        )
    b.add_block(
        "juntar",
        "step",
        "def juntar(pares, impares, quadrados):\n    return {}\n",
        inputs={"pares": "pares", "impares": "impares", "quadrados": "quadrados"},
    )
    b.add_block(
        "salvar",
        "load",
        "def salvar(resumo, destino='resumo.json'):\n    return destino\n",
        inputs={"resumo": "juntar"},
    )
    return b.to_ir()


def build_portao_wait_for_by_blocks() -> PipelineIR:
    b = PipelineBuilder(
        "portao_wait_for",
        description="O teste é portão para o resto; o aviso espera a publicação e o arquivo.",
    )
    b.add_block("ler_arquivo", "extract", "def ler_arquivo():\n    return []\n")
    b.add_block(
        "conferir", "test", "def conferir(linhas):\n    assert linhas\n", inputs={"linhas": "ler_arquivo"}
    )
    # portão (DoR-5): ordenar espera conferir; nos demais a ordem já vem pelos dados ou pelo wait_for
    b.add_block(
        "ordenar",
        "step",
        "def ordenar(linhas):\n    return linhas\n",
        inputs={"linhas": "ler_arquivo"},
        after=["conferir"],
        retries=2,
    )
    b.add_block(
        "publicar",
        "load",
        "def publicar(ordenadas):\n    return 0\n",
        inputs={"ordenadas": "ordenar"},
        executor={"kind": "docker", "image": "python:3.12-slim", "env": {"MODO": "teste"}},
    )
    b.add_block(
        "arquivar",
        "container",
        after=["publicar"],
        executor={"kind": "docker", "image": "alpine:3.20", "env": {}},
        params={"command": 'echo "olá do contêiner"'},
    )
    b.add_block("avisar", "notify", "def avisar(canal='email'):\n    print(canal)\n", after=["arquivar"])
    return b.to_ir()
