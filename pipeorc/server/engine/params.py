"""Resolução de `${param:nome}` (parâmetros da pipeline) e detecção de `${secret:nome}` (Sprint 2)."""

from __future__ import annotations

import re
from typing import Any

from pipeorc.i18n import t

_REF = re.compile(r"^\$\{(param|secret):([A-Za-z_][A-Za-z0-9_]*)\}$")


class ParamError(Exception):
    pass


def resolve_params(
    task_params: dict[str, Any], pipeline_params: dict[str, Any], run_params: dict[str, Any]
) -> dict[str, Any]:
    values = {**pipeline_params, **run_params}
    resolved: dict[str, Any] = {}
    for key, raw in task_params.items():
        if isinstance(raw, str):
            m = _REF.match(raw)
            if m:
                kind, name = m.groups()
                if kind == "secret":
                    raise ParamError(t("engine.secret_unsupported", param=key, name=name))
                if name not in values:
                    raise ParamError(t("engine.param_missing", param=key, name=name))
                resolved[key] = values[name]
                continue
        resolved[key] = raw
    return resolved
