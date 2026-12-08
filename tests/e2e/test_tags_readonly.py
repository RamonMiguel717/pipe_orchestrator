"""S3-10 — pipeline vinda de tags aparece como blocos somente leitura: código do módulo no editor,
origem indicada, exportar IR/YAML e uma explicação quando alguém tenta editar."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import editor, open_builder, select_block
from tests.e2e.conftest import open_ui, register_example, skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e

TASKS = ["carregar", "extrair_clientes", "extrair_vendas", "notificar", "transformar", "validar"]


def test_tags_pipeline_is_shown_as_read_only_blocks(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    page.set_default_timeout(15_000)
    page.set_viewport_size({"width": 1440, "height": 1000})
    open_ui(page, live_server, "/pipelines/etl_vendas")
    page.get_by_test_id("pipeline-open-builder").click()
    expect(page).to_have_url(f"{live_server.base_url}/builder/etl_vendas")

    banner = page.get_by_test_id("readonly-banner")
    expect(banner).to_contain_text("Esta pipeline veio de código")
    expect(banner).to_contain_text("etl_vendas.py")
    expect(page.locator("[data-testid^='block-node-']")).to_have_count(len(TASKS))
    # nada de edição: sem paleta, sem salvar/desfazer, sem remover bloco
    expect(page.get_by_test_id("palette")).to_have_count(0)
    for absent in ("builder-save", "builder-undo", "block-remove"):
        expect(page.get_by_test_id(absent)).to_have_count(0)
    expect(page.get_by_test_id("meta-description")).to_be_disabled()

    # o código vem do módulo, com o decorador, e as portas saem da assinatura
    select_block(page, "validar")
    lines = editor(page).locator(".view-lines")
    expect(lines).to_contain_text("def validar(vendas):")
    assert lines.inner_text().replace(" ", " ").startswith("@test")
    expect(page.get_by_test_id("port-validar-vendas")).to_have_class("block-port linked")
    expect(page.get_by_test_id("prop-name")).to_be_disabled()

    # tentar digitar explica que a origem é o código
    lines.click()
    page.keyboard.type("x")
    expect(page.get_by_test_id("readonly-attempt")).to_have_text(
        "A origem desta pipeline é o código: edite o arquivo .py e registre de novo."
    )
    assert "x" not in lines.inner_text().split("\n", 1)[0]


def pick(page: Page, test_id: str) -> None:
    """Escolhe o formato clicando no rótulo (o rádio fica por baixo dele, como num botão segmentado)."""
    page.get_by_test_id("export-dialog").locator("label").filter(has=page.get_by_test_id(test_id)).click()
    expect(page.get_by_test_id(test_id)).to_be_checked()


def test_tags_pipeline_exports_yaml_and_ir(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    open_builder(page, live_server, "/builder/etl_vendas")
    page.get_by_test_id("builder-export").click()
    dialog = page.get_by_test_id("export-dialog")
    expect(dialog).to_be_visible()

    pick(page, "export-yaml")
    text = page.get_by_test_id("export-text")
    expect(text).to_contain_text("name: etl_vendas")
    expect(text).to_contain_text("kind: tags")

    pick(page, "export-json")
    expect(text).to_contain_text('"name": "etl_vendas"')
    expect(text).to_contain_text('"kind": "tags"')

    with page.expect_download() as info:
        page.get_by_test_id("export-download").click()
    assert info.value.suggested_filename == "etl_vendas.v1.json"
