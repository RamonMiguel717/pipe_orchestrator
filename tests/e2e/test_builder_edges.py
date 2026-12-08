"""S3-04 — ligações de dados (arrastar da saída para um parâmetro), de ordem (ação explícita, tracejada) e
o portão do `test` aplicado aos blocos criados depois dele, com indicação e possibilidade de desligar."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, link, open_builder, save, select_block
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def edge(page: Page, edge_id: str):
    return page.locator(f".react-flow__edge[data-id='{edge_id}']")


def test_drag_creates_data_link_and_cycles_are_refused(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("ligacoes")
    add_block(page, "extract")
    add_block(page, "transform")

    link(page, "extrair", "transformar", "dados")
    data = edge(page, "data:extrair->transformar:dados")
    expect(data).to_have_count(1)
    expect(data).to_have_attribute("aria-label", "Dados de extrair para o parâmetro dados de transformar")
    expect(data).to_contain_class("edge-data")
    select_block(page, "transformar")
    expect(page.get_by_test_id("prop-source-dados")).to_have_value("block:extrair")

    # de volta (transformar -> extrair) criaria ciclo: o arrasto não liga nada
    page.get_by_test_id("palette-step").click()
    link(page, "transformar", "passo", "entrada")
    page.get_by_test_id("out-passo").drag_to(
        page.locator("[data-testid='port-transformar-dados'] .react-flow__handle")
    )
    expect(edge(page, "data:passo->transformar:dados")).to_have_count(0)
    expect(edge(page, "data:extrair->transformar:dados")).to_have_count(1)
    # nas propriedades, a opção que criaria ciclo vem desligada
    select_block(page, "transformar")
    expect(page.get_by_test_id("prop-source-dados").locator("option[value='block:passo']")).to_be_disabled()

    assert save(page) == "Versão 1 salva."
    tasks = {t["id"]: t for t in client.get("/pipelines/ligacoes/versions/1").json()["tasks"]}
    assert tasks["transformar"]["inputs"] == {"dados": "extrair"}
    assert tasks["passo"]["inputs"] == {"entrada": "transformar"}


def test_order_link_is_explicit_and_dashed(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("ordem")
    add_block(page, "load")
    add_block(page, "notify")
    expect(page.get_by_test_id("prop-after")).to_contain_text("Não espera por nenhum bloco")

    page.get_by_test_id("prop-after-add").select_option("carregar")
    order = edge(page, "order:carregar->notificar")
    expect(order).to_have_count(1)
    expect(order).to_contain_class("edge-order")
    expect(order.locator("path.react-flow__edge-path")).to_have_attribute(
        "style", re.compile(r"stroke-dasharray: 7,? 5")
    )

    select_block(page, "carregar")
    page.get_by_test_id("prop-source-dados").select_option("value")
    page.get_by_test_id("prop-value-dados").fill("[1, 2]")
    assert save(page) == "Versão 1 salva."
    tasks = {t["id"]: t for t in client.get("/pipelines/ordem/versions/1").json()["tasks"]}
    assert tasks["notificar"]["after"] == ["carregar"] and tasks["notificar"]["inputs"] == {}

    # remover a ligação de ordem
    select_block(page, "notificar")
    page.get_by_test_id("after-remove-carregar").click()
    expect(order).to_have_count(0)


def test_test_block_is_a_gate_for_blocks_added_after_it(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("portao")
    add_block(page, "extract")
    add_block(page, "test")
    link(page, "extrair", "testar", "dados")
    add_block(page, "notify")  # sai da paleta já esperando o portão
    expect(page.get_by_test_id("gate-notificar")).to_have_text("portão")
    gate = edge(page, "order:testar->notificar")
    expect(gate).to_contain_class("edge-order edge-gate")
    expect(gate).to_contain_text("portão")
    expect(page.get_by_test_id("after-testar")).to_contain_text("portão (teste)")

    add_block(page, "step")
    page.get_by_test_id("prop-source-entrada").select_option("block:extrair")
    expect(page.get_by_test_id("gate-passo")).to_be_visible()
    # desligar o portão de um bloco
    page.get_by_test_id("after-remove-testar").click()
    expect(page.get_by_test_id("gate-passo")).to_have_count(0)
    expect(edge(page, "order:testar->passo")).to_have_count(0)

    assert save(page) == "Versão 1 salva."
    tasks = {t["id"]: t for t in client.get("/pipelines/portao/versions/1").json()["tasks"]}
    assert tasks["notificar"]["after"] == ["testar"]
    assert tasks["passo"]["after"] == [] and tasks["passo"]["inputs"] == {"entrada": "extrair"}
    # blocos de antes do teste não esperam por ele
    assert tasks["extrair"]["after"] == []
