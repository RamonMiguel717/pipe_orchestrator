"""Carga dos plugins por entry points (S4-04, S4-07; DoR-7).

O núcleo nunca importa um plugin diretamente (ADR-0012): tudo passa por aqui, na partida do servidor e no
`doctor`. Um plugin com erro é isolado e listado com o motivo; o servidor sobe do mesmo jeito.
"""

from __future__ import annotations

import importlib.metadata
import logging
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

import pipeorc
from pipeorc.plugins.testing import CHECKS
from pipeorc.plugins.versions import SpecifierError, matches

log = logging.getLogger("pipeorc.plugins")

GROUPS = ("action_types", "executors", "connectors", "alerts")
CORE_NAMES = {
    "action_types": {"step", "test", "extract", "transform", "load", "notify", "container", "branch", "wait"},
    "executors": {"local", "docker"},
    "connectors": set(),
    "alerts": {"email", "webhook"},
}

OK, REFUSED, ERROR = "ok", "recusado", "erro"


@dataclass
class PluginInfo:
    name: str
    group: str
    package: str
    version: str
    state: str  # ok | recusado | erro
    message: str = ""

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class PluginRegistry:
    infos: list[PluginInfo] = field(default_factory=list)
    action_types: dict[str, Any] = field(default_factory=dict)
    executors: dict[str, Any] = field(default_factory=dict)
    connectors: dict[str, Any] = field(default_factory=dict)
    alerts: dict[str, Any] = field(default_factory=dict)

    def loaded(self, group: str) -> dict[str, Any]:
        loaded: dict[str, Any] = getattr(self, group)
        return loaded

    @property
    def problems(self) -> list[PluginInfo]:
        return [i for i in self.infos if i.state != OK]


EntryPointsFn = Callable[..., Iterable[Any]]


def _last_line(exc: BaseException) -> str:
    text = str(exc).strip().splitlines()
    detail = text[-1] if text else ""
    return f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__


def load_plugins(
    core_version: str | None = None, entry_points: EntryPointsFn = importlib.metadata.entry_points
) -> PluginRegistry:
    version = core_version or pipeorc.__version__
    reg = PluginRegistry()
    for group in GROUPS:
        for ep in sorted(entry_points(group=f"pipeorc.{group}"), key=lambda e: e.name):
            dist = getattr(ep, "dist", None)
            info = PluginInfo(
                name=ep.name,
                group=group,
                package=getattr(dist, "name", None) or "?",
                version=getattr(dist, "version", None) or "?",
                state=OK,
            )
            reg.infos.append(info)
            try:
                obj = ep.load()
                if isinstance(obj, type):
                    obj = obj()
            except Exception as e:  # noqa: BLE001 - plugin com erro é isolado (S4-04)
                info.state, info.message = ERROR, f"falhou ao importar: {_last_line(e)}"
                log.warning("plugin %s (%s): %s", ep.name, group, info.message)
                continue
            requires = getattr(obj, "requires_pipeorc", None)
            if not isinstance(requires, str) or not requires.strip():
                info.state = REFUSED
                info.message = "o plugin não declara 'requires_pipeorc' (a versão do pipeorc que ele aceita)"
                continue
            try:
                compatible = matches(requires, version)
            except SpecifierError as e:
                info.state, info.message = REFUSED, str(e)
                continue
            if not compatible:
                info.state = REFUSED
                info.message = f"o plugin {info.package} pede pipeorc {requires}; este é {version}"
                continue
            key = getattr(obj, "kind" if group == "executors" else "name", None)
            if key in CORE_NAMES[group]:
                info.state, info.message = REFUSED, f"o nome '{key}' é do núcleo do pipeorc"
                continue
            try:
                CHECKS[group](obj)
            except AssertionError as e:
                info.state, info.message = ERROR, str(e)
                continue
            if key != ep.name:
                info.state = ERROR
                info.message = f"o entry point se chama '{ep.name}', mas o objeto se chama '{key}'"
                continue
            loaded = reg.loaded(group)
            if key in loaded:
                owner = next(
                    i.package for i in reg.infos if i.group == group and i.name == key and i.state == OK
                )
                info.state, info.message = REFUSED, f"o nome '{key}' já foi carregado por {owner}"
                continue
            loaded[key] = obj
            log.info("plugin %s (%s) carregado de %s %s", key, group, info.package, info.version)
    return reg
