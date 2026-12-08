"""Entry points falsos para testar a carga de plugins sem instalar pacotes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class FakeDist:
    name: str
    version: str


class FakeEntryPoint:
    def __init__(self, name: str, target: Any, package: str = "pacote-teste", version: str = "1.0"):
        self.name = name
        self._target = target
        self.dist = FakeDist(package, version)

    def load(self) -> Any:
        if isinstance(self._target, BaseException):
            raise self._target
        return self._target


def fake_entry_points(groups: dict[str, list[FakeEntryPoint]]):
    def entry_points(*, group: str) -> list[FakeEntryPoint]:
        return groups.get(group.removeprefix("pipeorc."), [])

    return entry_points


class GoodType:
    name = "teste.sql"
    label = "SQL de teste"
    description = "tipo de teste"
    icon = "database"
    color = "#0e7490"
    code_template = "def {nome}():\n    return 'SELECT 1'\n"
    requires_pipeorc = ">=0.4"


class GoodChannel:
    name = "teste.canal"
    config_schema: dict = {"type": "object"}
    requires_pipeorc = ">=0.4"

    def __init__(self) -> None:
        self.sent: list = []

    def send(self, event, config):
        self.sent.append((event, config))


class GoodConnector:
    name = "teste.banco"
    config_schema: dict = {"type": "object"}
    requires_pipeorc = ">=0.4"

    def open(self, config):
        return ("cliente", config)


class GoodExecutor:
    kind = "teste.remoto"
    requires_pipeorc = ">=0.4"

    async def run(self, ctx, on_log):  # pragma: no cover - não executado nos testes de carga
        raise NotImplementedError

    async def cancel(self, attempt_key):  # pragma: no cover
        return None

    async def health(self):  # pragma: no cover
        raise NotImplementedError
