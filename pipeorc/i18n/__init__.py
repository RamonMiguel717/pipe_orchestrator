"""Catálogo de textos para o usuário (DoD D5). Idioma inicial: pt-BR (decisão A3)."""

from __future__ import annotations

from typing import Any

from pipeorc.i18n import pt_BR

_CATALOG: dict[str, str] = pt_BR.MESSAGES


def t(key: str, **kwargs: Any) -> str:
    """Devolve o texto da chave formatado. Chave desconhecida devolve a própria chave (nunca quebra)."""
    template = _CATALOG.get(key, key)
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        return template
