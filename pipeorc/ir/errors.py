"""Tradução de erros de validação do Pydantic para a lista de detalhes da API (pt-BR)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import ValidationError

_TYPE_MESSAGES = {
    "missing": "campo obrigatório ausente",
    "extra_forbidden": "campo não reconhecido",
    "string_pattern_mismatch": "formato inválido",
    "literal_error": "valor fora dos aceitos",
    "union_tag_invalid": "valor de 'kind' inválido",
    "union_tag_not_found": "falta o campo 'kind'",
    "greater_than_equal": "valor abaixo do mínimo",
    "too_short": "lista vazia",
    "string_too_short": "texto vazio",
    "int_type": "esperado um número inteiro",
    "dict_type": "esperado um objeto",
    "list_type": "esperada uma lista",
    "string_type": "esperado um texto",
}


def details_from_errors(
    errors: Iterable[Mapping[str, Any]], skip: tuple[str, ...] = ()
) -> list[dict[str, Any]]:
    details = []
    for err in errors:
        loc = ".".join(str(p) for p in err["loc"] if p not in skip)
        if err["type"] == "value_error":
            message = str(err["ctx"].get("error", err["msg"])) if err.get("ctx") else err["msg"]
            message = message.removeprefix("Value error, ")
        else:
            message = _TYPE_MESSAGES.get(err["type"], err["msg"])
        details.append({"field": loc, "message": message, "type": err["type"]})
    return details


def validation_details(exc: ValidationError) -> list[dict[str, Any]]:
    return details_from_errors(exc.errors())
