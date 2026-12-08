"""S3-02 — pipeline nova (nome, descrição, agendamento), adicionar, renomear, remover, desfazer/refazer.
DoR-8 — sair da tela com mudanças não salvas pede confirmação."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, code_text, editor, open_builder, rename, save, select_block
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def nodes(page: Page):
    return page.locator("[data-testid^='block-node-']")


def test_new_pipeline_add_rename_remove_and_save(live_server, client, page: Page):
    open_builder(page, live_server)
    expect(page.get_by_role("heading", name="Nova pipeline")).to_be_visible()
    expect(page.get_by_test_id("builder-canvas-empty")).to_be_visible()
    page.get_by_test_id("meta-name").fill("resumo_diario")
    page.get_by_test_id("meta-description").fill("Resumo do dia")
    page.get_by_test_id("meta-schedule").fill("0 6 * * *")

    # adicionar pelo clique e pelo teclado (Enter na paleta)
    assert add_block(page, "extract") == "extrair"
    page.get_by_test_id("palette-step").focus()
    page.keyboard.press("Enter")
    expect(nodes(page)).to_have_count(2)
    expect(page.get_by_test_id("prop-name")).to_have_value("passo")

    # renomear muda o nó, a função no código e as ligações
    page.get_by_test_id("prop-source-entrada").select_option("block:extrair")
    rename(page, "extrair", "ler_vendas")
    expect(page.get_by_test_id("block-node-extrair")).to_have_count(0)
    expect(editor(page).locator(".view-lines")).to_contain_text("ler_vendas")
    assert code_text(page).startswith("def ler_vendas():")
    select_block(page, "passo")
    expect(page.get_by_test_id("prop-source-entrada")).to_have_value("block:ler_vendas")

    # nome inválido ou repetido não é aplicado
    field = page.get_by_test_id("prop-name")
    field.fill("2bloco")
    expect(page.get_by_test_id("block-props")).to_contain_text("Use letras, números e _")
    field.fill("ler_vendas")
    expect(page.get_by_test_id("block-props")).to_contain_text("Já existe um bloco com esse nome.")
    field.press("Escape")
    expect(field).to_have_value("passo")

    # remover pede confirmação
    add_block(page, "notify")
    page.get_by_test_id("block-remove").click()
    dialog = page.get_by_test_id("block-remove-dialog")
    expect(dialog).to_contain_text("Remover o bloco notificar?")
    dialog.get_by_role("button", name="Sim, remover").click()
    expect(nodes(page)).to_have_count(2)

    assert save(page) == "Versão 1 salva."
    expect(page).to_have_url(f"{live_server.base_url}/builder/resumo_diario")
    expect(page.get_by_test_id("meta-name")).to_be_disabled()
    pipeline = client.get("/pipelines/resumo_diario").json()
    assert pipeline["source_kind"] == "builder" and pipeline["description"] == "Resumo do dia"
    assert pipeline["schedule"] == "0 6 * * *"
    ir = client.get("/pipelines/resumo_diario/versions/1").json()
    assert [t["id"] for t in ir["tasks"]] == ["ler_vendas", "passo"]
    assert ir["tasks"][1]["inputs"] == {"entrada": "ler_vendas"}


def test_undo_and_redo_with_buttons_and_keyboard(live_server, page: Page):
    open_builder(page, live_server)
    undo, redo = page.get_by_test_id("builder-undo"), page.get_by_test_id("builder-redo")
    expect(undo).to_be_disabled()
    add_block(page, "extract")
    add_block(page, "load")
    expect(nodes(page)).to_have_count(2)

    undo.click()
    expect(nodes(page)).to_have_count(1)
    redo.click()
    expect(nodes(page)).to_have_count(2)

    # atalhos valem fora dos campos e do editor
    page.get_by_test_id("builder-canvas").click(position={"x": 30, "y": 30})
    page.keyboard.press("Control+Z")
    expect(nodes(page)).to_have_count(1)
    page.keyboard.press("Control+Y")
    expect(nodes(page)).to_have_count(2)

    rename(page, "carregar", "gravar")
    page.get_by_test_id("builder-canvas").click(position={"x": 30, "y": 30})
    page.keyboard.press("Control+Z")
    expect(page.get_by_test_id("block-node-carregar")).to_be_visible()
    page.keyboard.press("Control+Shift+Z")
    expect(page.get_by_test_id("block-node-gravar")).to_be_visible()


def test_leaving_with_unsaved_changes_asks_first(live_server, page: Page):
    open_builder(page, live_server)
    expect(page.get_by_test_id("builder-dirty")).to_have_text("Tudo salvo")
    add_block(page, "step")
    expect(page.get_by_test_id("builder-dirty")).to_have_text("Mudanças não salvas")

    page.get_by_role("link", name="Runs", exact=True).click()
    dialog = page.get_by_test_id("leave-dialog")
    expect(dialog).to_contain_text("Sair sem salvar?")
    dialog.get_by_role("button", name="Continuar editando").click()
    expect(dialog).to_have_count(0)
    expect(page).to_have_url(f"{live_server.base_url}/builder/new")
    expect(nodes(page)).to_have_count(1)

    page.get_by_role("link", name="Runs", exact=True).click()
    page.get_by_test_id("leave-dialog").get_by_role("button", name="Sair sem salvar").click()
    expect(page).to_have_url(f"{live_server.base_url}/runs")
