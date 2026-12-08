"""Contratos de plugin (arquitetura §11; DoR-7 e DoR-8). Estáveis a partir da Sprint 4.

Cada entry point aponta para um objeto (ou uma classe sem argumentos) que segue um destes contratos e
declara `requires_pipeorc`, a faixa de versões do núcleo que ele aceita (ex.: ">=0.5,<1").
Nomes de plugin levam prefixo: `prefixo.nome` (ex.: `exemplo.sql`).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Protocol, runtime_checkable

from pipeorc.server.executors.base import AttemptContext, AttemptResult, ExecutorHealth, OnLog


@runtime_checkable
class ActionType(Protocol):
    """Tipo de ação (grupo `pipeorc.action_types`). Aparece na paleta e vira tag (`@exemplo.sql`).

    Ganchos opcionais:
      on_before_dispatch(ctx: AttemptContext) -> None   no servidor, antes de cada tentativa
      on_result(valor, ctx: dict) -> Any                no runner, transforma o retorno da função
    """

    name: str
    label: str
    description: str
    icon: str
    color: str
    code_template: str
    requires_pipeorc: str


@runtime_checkable
class Executor(Protocol):
    """Executor (grupo `pipeorc.executors`); escolhido por `executor.kind` na IR."""

    kind: str
    requires_pipeorc: str

    async def run(self, ctx: AttemptContext, on_log: OnLog) -> AttemptResult: ...

    async def cancel(self, attempt_key: str) -> None: ...

    async def health(self) -> ExecutorHealth: ...


@runtime_checkable
class Connector(Protocol):
    """Conector (grupo `pipeorc.connectors`).

    Usado no código do passo com `pipeorc.connect(nome, **config)`.
    """

    name: str
    config_schema: dict[str, Any]
    requires_pipeorc: str

    def open(self, config: dict[str, Any]) -> Any: ...


@dataclass
class AlertEvent:
    """O que um canal de alerta recebe quando um run falha (DoR-12)."""

    pipeline: str
    version: int
    run_id: str
    state: str
    failed_task: str | None
    error: str | None
    log_tail: str
    url: str
    started_at: str | None
    finished_at: str | None
    trigger: str
    test: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@runtime_checkable
class AlertChannel(Protocol):
    """Canal de alerta (grupo `pipeorc.alerts`). `send` pode ser síncrono ou `async`.

    `config` traz pelo menos `target` (o destino da regra, já com segredos resolvidos).
    Erro em `send` vira um envio com falha, registrado; nunca muda o run.
    """

    name: str
    config_schema: dict[str, Any]
    requires_pipeorc: str

    def send(self, event: AlertEvent, config: dict[str, Any]) -> Any: ...
