"""Fixtures dos testes de ponta a ponta: servidor real (tests.integration.conftest) + Playwright.

Pré-requisitos: interface compilada (``cd web && npm run build``) e Chromium do Playwright
(``python -m playwright install chromium``). Sem o build, os módulos se auto-pulam.
"""

from __future__ import annotations

import pathlib
import re

import pytest

# Reexporta as fixtures do servidor real (pytest descobre fixtures importadas no namespace do conftest).
from tests.integration.conftest import (  # noqa: F401
    ServerHandle,
    client,
    home,
    live_server,
    register_example,
    register_ir,
    run_and_wait,
    server_factory,
    wait_run,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
STATIC_INDEX = ROOT / "pipeorc" / "server" / "static" / "index.html"
UI_MISSING_REASON = (
    "interface não compilada (pipeorc/server/static/index.html ausente); rode `npm run build` em web/"
)

RUN_TIMEOUT_MS = 120_000


def skip_without_ui() -> None:
    """Chamado no topo de cada módulo e2e: pula o módulo inteiro sem o build da interface."""
    if not STATIC_INDEX.exists():
        pytest.skip(UI_MISSING_REASON, allow_module_level=True)


def open_ui(page, server: ServerHandle, path: str = "/pipelines", *, with_token: bool = True):
    """Abre a interface como `pipeorc ui` faz: base_url + caminho + #token=… (quando pedido)."""
    url = f"{server.base_url}{path}"  # padrão na lista de pipelines: desde a S4-01, `/` abre a Visão geral
    if with_token:
        url += f"#token={server.token}"
    page.goto(url)
    if with_token:
        page.wait_for_selector("[data-testid='app-header']")
    return page


@pytest.fixture
def ui(live_server: ServerHandle, page):  # noqa: F811 - fixture reexportada acima
    """Página já autenticada na lista de pipelines."""
    page.set_default_timeout(15_000)
    return open_ui(page, live_server)


RUN_URL = re.compile(r"/runs/[^/?#]+$")
