"""D-11 — a interface reabre o fluxo de eventos quando o servidor reinicia."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, register_example, run_and_wait, skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def test_pipelines_page_updates_after_server_restart(server_factory, page: Page, exemplo_etl):
    first = server_factory()
    with first.client() as c:
        register_example(c, exemplo_etl)
    open_ui(page, first)
    last = page.get_by_test_id("pipeline-row-etl_vendas")
    expect(last).to_contain_text("Nunca executada")

    # servidor cai e volta na mesma porta; a página não é recarregada
    server_factory.stop(first)
    second = server_factory(port=first.settings.port)
    with second.client() as c:
        run = run_and_wait(c, "etl_vendas")
    assert run["state"] == "SUCCESS"
    # sem run em andamento a lista não consulta sozinha: só o fluxo de eventos reaberto atualiza a linha
    expect(last).to_contain_text("Sucesso", timeout=30_000)
