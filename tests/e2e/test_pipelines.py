"""S0-39 — página de pipelines lista nome, descrição, versão atual, agendamento e último run."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, register_example, run_and_wait, skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def test_lists_registered_pipeline(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    open_ui(page, live_server)
    row = page.get_by_test_id("pipeline-row-etl_vendas")
    expect(row).to_be_visible()
    expect(row).to_contain_text("etl_vendas")
    expect(row).to_contain_text("Extrai vendas e clientes, valida, transforma e carrega o resumo.")
    expect(row).to_contain_text("v1")
    expect(row).to_contain_text("0 6 * * *")
    expect(row).to_contain_text("Nunca executada")
    expect(row.get_by_role("button", name="Executar")).to_be_enabled()
    # cabeçalhos em pt-BR
    table = page.get_by_test_id("pipelines-table")
    for header in ("Nome", "Descrição", "Versão", "Agendamento", "Último run"):
        expect(table.get_by_role("columnheader", name=header)).to_be_visible()


def test_shows_last_run_state_and_links_to_detail(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    run = run_and_wait(client, "etl_vendas")
    assert run["state"] == "SUCCESS"
    open_ui(page, live_server)
    last = page.get_by_test_id("last-run-etl_vendas")
    expect(last).to_contain_text("Sucesso")
    last.click()
    expect(page).to_have_url(f"{live_server.base_url}/runs/{run['id']}")
    expect(page.get_by_test_id("run-state")).to_have_text("Sucesso")


def test_name_links_to_pipeline_detail(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    open_ui(page, live_server)
    page.get_by_test_id("pipeline-row-etl_vendas").get_by_role("link", name="etl_vendas").click()
    expect(page).to_have_url(f"{live_server.base_url}/pipelines/etl_vendas")
    expect(page.get_by_test_id("pipeline-graph")).to_be_visible()
