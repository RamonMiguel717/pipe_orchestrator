"""Tags do núcleo e tags dos tipos de plugin (ADR-0004, Emenda 1; DoR-8). SÓ BIBLIOTECA PADRÃO.

    from pipeorc.tags import step, exemplo

    @exemplo.sql
    def vendas(): ...

Um tipo de plugin se chama `prefixo.nome` e é lido dos entry points `pipeorc.action_types`. A tag só
precisa do nome do tipo: o código do plugin não é importado aqui (nem na descoberta da pipeline).
"""

from __future__ import annotations

import importlib.metadata
from collections.abc import Callable
from typing import Any

from pipeorc.sdk import messages as msg
from pipeorc.sdk.tags import (
    branch,
    container,
    extract,
    load,
    make_tag,
    notify,
    pipeline,
    step,
    test,
    transform,
    wait,
)

GROUP = "pipeorc.action_types"

__all__ = [
    "branch",
    "container",
    "extract",
    "load",
    "notify",
    "pipeline",
    "step",
    "test",
    "transform",
    "wait",
]


def plugin_type_names() -> list[str]:
    """Nomes `prefixo.nome` declarados pelos pacotes instalados (sem importar os plugins)."""
    return sorted({ep.name for ep in importlib.metadata.entry_points(group=GROUP) if "." in ep.name})


class PluginTags:
    """Espaço de nomes de um prefixo: `exemplo.sql` vira `PluginTags('exemplo').sql`."""

    def __init__(self, prefix: str, names: list[str]):
        self._prefix = prefix
        self._names = names
        for name in names:
            setattr(self, name, make_tag(f"{prefix}.{name}"))

    def __getattr__(self, name: str) -> Callable[..., Any]:
        if name.startswith("_"):
            raise AttributeError(name)
        raise AttributeError(
            msg.PLUGIN_TYPE_MISSING.format(prefix=self._prefix, name=name, available=", ".join(self._names))
        )

    def __repr__(self) -> str:
        return f"<tags do plugin {self._prefix}: {', '.join(self._names)}>"


def __getattr__(prefix: str) -> PluginTags:
    if prefix.startswith("_"):
        raise AttributeError(prefix)
    names = [n.split(".", 1)[1] for n in plugin_type_names() if n.split(".", 1)[0] == prefix]
    if not names:
        # ImportError (e não AttributeError) para a mensagem chegar inteira em `from pipeorc.tags import x`
        raise ImportError(msg.PLUGIN_PREFIX_MISSING.format(prefix=prefix), name=__name__)
    return PluginTags(prefix, names)
