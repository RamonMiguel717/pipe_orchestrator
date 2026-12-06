"""Fixtures compartilhadas."""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXEMPLOS = ROOT / "exemplos"
PYTHON = sys.executable


@pytest.fixture(scope="session")
def root() -> pathlib.Path:
    return ROOT


@pytest.fixture(scope="session")
def exemplo_etl() -> pathlib.Path:
    return EXEMPLOS / "etl_vendas.py"


@pytest.fixture(scope="session")
def python() -> str:
    return PYTHON


def docker_skip_reason() -> str | None:
    """S1-14: testes `docker` pulam com motivo claro quando o Docker não está pronto.

    `PIPEORC_TEST_DOCKER=off` força o pulo (para conferir que o `check` fica verde sem Docker).
    """
    import os

    if os.environ.get("PIPEORC_TEST_DOCKER", "").lower() in ("0", "off", "no", "false"):
        return "testes docker desligados por PIPEORC_TEST_DOCKER=off"
    from pipeorc.doctor import docker_status

    d = docker_status()
    if d.status != "ready":
        return f"Docker indisponível ({d.status}): {d.message}"
    return None


def pytest_collection_modifyitems(config, items):
    """Testes e2e por último: a API síncrona do Playwright deixa um event loop ativo na thread principal
    pelo resto da sessão, o que impede o pytest-asyncio de rodar testes assíncronos depois dele."""
    items.sort(key=lambda item: item.get_closest_marker("e2e") is not None)
    docker_items = [item for item in items if item.get_closest_marker("docker") is not None]
    if docker_items:
        reason = docker_skip_reason()
        if reason is not None:
            for item in docker_items:
                item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture(autouse=True)
def _reset_tag_registry():
    from pipeorc.sdk import tags

    tags.reset_registry()
    yield
    tags.reset_registry()
