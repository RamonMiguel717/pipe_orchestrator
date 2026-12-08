"""`pipeorc.connect(nome, **config)`: abre um conector de plugin no passo (DoR-9). SÓ BIBLIOTECA PADRÃO."""

from __future__ import annotations

from typing import Any

GROUP = "pipeorc.connectors"


def connect(name: str, **config: Any) -> Any:
    """Abre o conector `name` (ex.: 'acme.postgres') com a configuração dada e devolve o cliente."""
    import importlib.metadata  # só aqui: custa ~0,1 s e todo passo importa o pacote

    eps = list(importlib.metadata.entry_points(group=GROUP, name=name))
    if not eps:
        installed = sorted(ep.name for ep in importlib.metadata.entry_points(group=GROUP))
        raise LookupError(
            f"o conector '{name}' não está instalado no Python que executa o passo. "
            f"Instalados: {', '.join(installed) or 'nenhum'}"
        )
    obj = eps[0].load()
    if isinstance(obj, type):
        obj = obj()
    return obj.open(dict(config))
