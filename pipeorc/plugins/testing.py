"""Teste de conformidade reutilizável por autores de plugin (S4-05, DoR-10).

    from pipeorc.plugins.testing import check_action_type
    from meu_plugin import sql

    def test_contrato():
        check_action_type(sql)

Cada função levanta `AssertionError` com a lista do que falta, em pt-BR.
"""

from __future__ import annotations

import inspect
import re
from typing import Any

from pipeorc.plugins.versions import SpecifierError, parse_specifier

PLUGIN_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _text(obj: Any, attr: str, problems: list[str]) -> None:
    value = getattr(obj, attr, None)
    if not isinstance(value, str) or not value.strip():
        problems.append(f"falta o texto '{attr}'")


def _plugin_name(obj: Any, attr: str, problems: list[str]) -> None:
    value = getattr(obj, attr, None)
    if not isinstance(value, str) or not PLUGIN_NAME_RE.match(value):
        problems.append(f"'{attr}' precisa ter prefixo, em minúsculas: 'prefixo.nome' (recebido {value!r})")


def _requires(obj: Any, problems: list[str]) -> None:
    value = getattr(obj, "requires_pipeorc", None)
    if not isinstance(value, str) or not value.strip():
        problems.append("falta 'requires_pipeorc' (ex.: '>=0.5,<1')")
        return
    try:
        parse_specifier(value)
    except SpecifierError as e:
        problems.append(str(e))


def _callable(obj: Any, attr: str, problems: list[str], *, coroutine: bool | None = None) -> None:
    fn = getattr(obj, attr, None)
    if not callable(fn):
        problems.append(f"falta o método '{attr}'")
        return
    if coroutine is True and not inspect.iscoroutinefunction(fn):
        problems.append(f"'{attr}' precisa ser 'async def'")


def _schema(obj: Any, problems: list[str]) -> None:
    if not isinstance(getattr(obj, "config_schema", None), dict):
        problems.append("'config_schema' precisa ser um dicionário (JSON Schema da configuração)")


def _raise(kind: str, obj: Any, problems: list[str]) -> None:
    if problems:
        name = getattr(obj, "name", None) or getattr(obj, "kind", None) or repr(obj)
        raise AssertionError(f"{kind} '{name}' fora do contrato: " + "; ".join(problems))


def check_action_type(obj: Any) -> None:
    problems: list[str] = []
    _plugin_name(obj, "name", problems)
    for attr in ("label", "description", "icon", "code_template"):
        _text(obj, attr, problems)
    color = getattr(obj, "color", None)
    if not isinstance(color, str) or not COLOR_RE.match(color):
        problems.append(f"'color' precisa ser uma cor '#rrggbb' (recebido {color!r})")
    _requires(obj, problems)
    for hook in ("on_before_dispatch", "on_result"):
        if getattr(obj, hook, None) is not None and not callable(getattr(obj, hook)):
            problems.append(f"'{hook}' precisa ser uma função")
    _raise("tipo de ação", obj, problems)


def check_executor(obj: Any) -> None:
    problems: list[str] = []
    _plugin_name(obj, "kind", problems)
    _requires(obj, problems)
    for method in ("run", "cancel", "health"):
        _callable(obj, method, problems, coroutine=True)
    _raise("executor", obj, problems)


def check_connector(obj: Any) -> None:
    problems: list[str] = []
    _plugin_name(obj, "name", problems)
    _schema(obj, problems)
    _requires(obj, problems)
    _callable(obj, "open", problems)
    _raise("conector", obj, problems)


def check_alert_channel(obj: Any) -> None:
    problems: list[str] = []
    _plugin_name(obj, "name", problems)
    _schema(obj, problems)
    _requires(obj, problems)
    _callable(obj, "send", problems)
    _raise("canal de alerta", obj, problems)


CHECKS = {
    "action_types": check_action_type,
    "executors": check_executor,
    "connectors": check_connector,
    "alerts": check_alert_channel,
}
