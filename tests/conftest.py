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


def pytest_collection_modifyitems(config, items):
    """Testes e2e por último: a API síncrona do Playwright deixa um event loop ativo na thread principal
    pelo resto da sessão, o que impede o pytest-asyncio de rodar testes assíncronos depois dele."""
    items.sort(key=lambda item: item.get_closest_marker("e2e") is not None)


@pytest.fixture(autouse=True)
def _reset_tag_registry():
    from pipeorc.sdk import tags

    tags.reset_registry()
    yield
    tags.reset_registry()
