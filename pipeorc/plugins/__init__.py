"""Plugins do pipeorc: contratos (`Protocol`), carga por entry points e teste de conformidade (B13).

Grupos de entry points: `pipeorc.action_types`, `pipeorc.executors`, `pipeorc.connectors`, `pipeorc.alerts`.
Guia passo a passo: `exemplos/plugin-exemplo/README.md`.
"""

from pipeorc.plugins.protocols import ActionType, AlertChannel, AlertEvent, Connector, Executor

__all__ = ["ActionType", "AlertChannel", "AlertEvent", "Connector", "Executor"]
