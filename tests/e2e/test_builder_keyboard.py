"""S3-14 — as operações principais do construtor funcionam só com o teclado: nomear, adicionar bloco,
selecionar um bloco no desenho, ligar pelas propriedades, salvar, desfazer e remover.
O contraste das cores dos tipos é conferido em web/tests/typeContrast.test.ts."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import open_builder
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def nodes(page: Page):
    return page.locator("[data-testid^='block-node-']")


def choose_with_arrows(page: Page, test_id: str, value: str) -> None:
    """Muda um <select> só com as setas, como quem usa o teclado."""
    field = page.get_by_test_id(test_id)
    field.focus()
    for _ in range(6):
        if field.input_value() == value:
            return
        page.keyboard.press("ArrowDown")
    assert field.input_value() == value


def test_main_operations_by_keyboard_only(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").focus()
    page.keyboard.type("teclado")

    # Tab sai do nome e chega aos campos seguintes, sem armadilha de foco
    page.keyboard.press("Tab")
    expect(page.get_by_test_id("meta-description")).to_be_focused()

    # adicionar: Enter e Espaço nos itens da paleta
    page.get_by_test_id("palette-extract").focus()
    page.keyboard.press("Enter")
    page.get_by_test_id("palette-load").focus()
    page.keyboard.press("Space")
    expect(nodes(page)).to_have_count(2)
    expect(page.get_by_test_id("prop-name")).to_have_value("carregar")

    # ligar pelas propriedades (alternativa ao arrasto)
    choose_with_arrows(page, "prop-source-dados", "block:extrair")
    expect(page.locator("[data-testid='port-carregar-dados']")).to_have_class("block-port linked")

    # selecionar um bloco no desenho: foco no nó e Enter
    page.locator(".react-flow__node[data-id='extrair']").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_test_id("prop-name")).to_have_value("extrair")

    # nós e ligações têm nomes em português para o leitor de tela
    expect(page.locator(".react-flow__node[data-id='extrair']")).to_have_attribute(
        "aria-label", "Selecionar o bloco extrair"
    )
    expect(page.locator(".react-flow__edge[data-id='data:extrair->carregar:dados']")).to_have_attribute(
        "aria-label", "Dados de extrair para o parâmetro dados de carregar"
    )
    expect(page.get_by_role("button", name="Aproximar")).to_be_visible()

    # salvar com Ctrl+S, mesmo com o foco num campo
    page.get_by_test_id("meta-description").focus()
    page.keyboard.press("Control+S")
    expect(page.get_by_test_id("builder-notice")).to_have_text("Versão 1 salva.")

    # remover: botão, diálogo e confirmação pelo teclado
    page.get_by_test_id("block-remove").focus()
    page.keyboard.press("Enter")
    dialog = page.get_by_test_id("block-remove-dialog")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Sim, remover").focus()
    page.keyboard.press("Enter")
    expect(nodes(page)).to_have_count(1)

    # desfazer fora dos campos traz o bloco de volta
    page.get_by_test_id("builder-undo").focus()
    page.keyboard.press("Enter")
    expect(nodes(page)).to_have_count(2)
