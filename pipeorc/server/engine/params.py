"""Resolução de `${param:nome}` e `${secret:nome}` no despacho de uma tentativa.

Segredos nunca vão para o `task.json`: o parâmetro vira o marcador `{"$secret": "NOME"}` e o valor viaja só
pela variável de ambiente `PIPEORC_SECRET_NOME`, que o runner lê na hora de chamar a função (B12, S2-12).
No `env` do executor (Docker), referências podem aparecer no meio do texto (ex.: `postgres://u:${secret:PW}@h`).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from pipeorc.i18n import t
from pipeorc.ir import Task

_WHOLE_REF = re.compile(r"^\$\{(param|secret):([A-Za-z_][A-Za-z0-9_]*)\}$")
_SECRET_IN_TEXT = re.compile(r"\$\{secret:([A-Za-z_][A-Za-z0-9_]*)\}")
SECRET_ENV_PREFIX = "PIPEORC_SECRET_"
MIN_MASK_LENGTH = 4


class ParamError(Exception):
    pass


@dataclass
class Resolved:
    params: dict[str, Any]
    env: dict[str, str] = field(default_factory=dict)
    secret_values: set[str] = field(default_factory=set)


def secret_refs(task: Task) -> set[str]:
    """Nomes de segredos que a tarefa usa (params e env do executor)."""
    names: set[str] = set()
    for raw in task.params.values():
        if isinstance(raw, str):
            m = _WHOLE_REF.match(raw)
            if m and m.group(1) == "secret":
                names.add(m.group(2))
    env = getattr(task.executor, "env", None) or {}
    for value in env.values():
        names.update(_SECRET_IN_TEXT.findall(value))
    return names


def resolve(
    task: Task,
    pipeline_params: dict[str, Any],
    run_params: dict[str, Any],
    secrets: Mapping[str, str] | None = None,
) -> Resolved:
    secrets = secrets or {}
    values = {**pipeline_params, **run_params}
    out = Resolved(params={})
    for key, raw in task.params.items():
        if isinstance(raw, str):
            m = _WHOLE_REF.match(raw)
            if m:
                kind, name = m.groups()
                if kind == "param":
                    if name not in values:
                        raise ParamError(t("engine.param_missing", param=key, name=name))
                    out.params[key] = values[name]
                    continue
                if name not in secrets:
                    raise ParamError(t("engine.secret_missing_one", name=name))
                out.params[key] = {"$secret": name}
                out.env[SECRET_ENV_PREFIX + name] = secrets[name]
                out.secret_values.add(secrets[name])
                continue
        out.params[key] = raw

    env_spec = getattr(task.executor, "env", None) or {}
    for var, template in env_spec.items():

        def _sub(m: re.Match[str]) -> str:
            name = m.group(1)
            if name not in secrets:
                raise ParamError(t("engine.secret_missing_one", name=name))
            out.secret_values.add(secrets[name])
            return secrets[name]

        out.env[var] = _SECRET_IN_TEXT.sub(_sub, template)
    return out


def resolve_params(
    task_params: dict[str, Any], pipeline_params: dict[str, Any], run_params: dict[str, Any]
) -> dict[str, Any]:
    """Compatibilidade: só `${param:}` (segredos exigem `resolve`)."""
    values = {**pipeline_params, **run_params}
    resolved: dict[str, Any] = {}
    for key, raw in task_params.items():
        if isinstance(raw, str):
            m = _WHOLE_REF.match(raw)
            if m:
                kind, name = m.groups()
                if kind == "secret":
                    raise ParamError(t("engine.secret_missing_one", name=name))
                if name not in values:
                    raise ParamError(t("engine.param_missing", param=key, name=name))
                resolved[key] = values[name]
                continue
        resolved[key] = raw
    return resolved


def mask(line: str, secret_values: set[str]) -> str:
    """Troca valores de segredos conhecidos por ***. Valores muito curtos não são mascarados (S2-13)."""
    for value in sorted(secret_values, key=len, reverse=True):
        if len(value) >= MIN_MASK_LENGTH and value in line:
            line = line.replace(value, "***")
    return line
