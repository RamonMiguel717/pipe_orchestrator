"""S3-01 — paleta com os tipos de ação: ícone, cor e modelo de código. Na Sprint 4 a lista vem do servidor
(`GET /action-types`) e `branch`/`wait` perdem o aviso e ganham propriedades próprias (S4-10)."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, code_text, open_builder
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e

# cor de cada tipo (web/src/graph/taskTypes.ts) em rgb, como o navegador devolve
ACCENTS = {
    "extract": "rgb(37, 99, 235)",
    "test": "rgb(180, 83, 9)",
    "transform": "rgb(124, 58, 237)",
    "load": "rgb(22, 163, 74)",
    "notify": "rgb(13, 148, 136)",
    "step": "rgb(107, 114, 128)",
    "container": "rgb(8, 145, 178)",
    "branch": "rgb(234, 88, 12)",
    "wait": "rgb(71, 85, 105)",
}
LABELS = {
    "extract": "Extração",
    "test": "Teste",
    "transform": "Transformação",
    "load": "Carga",
    "notify": "Notificação",
    "step": "Passo",
    "container": "Contêiner",
    "branch": "Ramificação",
    "wait": "Espera",
}
# primeira linha e um trecho de cada modelo (docs/03-criterios-aceite/sprint-3.md)
TEMPLATES = {
    "extract": ("def extrair():", "Use caminhos completos"),
    "test": ("def testar(dados):", 'assert dados, "nenhum dado recebido"'),
    "transform": ("def transformar(dados):", "resultado = dados"),
    "load": ("def carregar(dados):", "return len(dados)"),
    "notify": ("def notificar():", 'print("pipeline concluída")'),
    "step": ("def passo(entrada):", "return entrada"),
    "branch": ("def ramificar(dados):", 'return "nome_do_bloco"'),
    "wait": ("def esperar():", "return os.path.exists("),
}


def test_palette_lists_every_type_with_icon_and_color(live_server, page: Page):
    open_builder(page, live_server)
    palette = page.get_by_test_id("palette")
    expect(palette.get_by_role("button")).to_have_count(9)
    for type_, accent in ACCENTS.items():
        item = page.get_by_test_id(f"palette-{type_}")
        expect(item).to_have_accessible_name(f"Adicionar bloco de {LABELS[type_].lower()}")
        expect(item).to_contain_text(LABELS[type_], ignore_case=True)
        expect(item.locator("svg.block-icon")).to_have_count(1)
        expect(item).to_have_css("border-left-color", accent)
        expect(item.locator(".block-node-icon")).to_have_css("background-color", accent)
        expect(item).not_to_contain_text("Sprint 4")


@pytest.mark.parametrize("type_", sorted(TEMPLATES))
def test_each_type_starts_with_its_code_template(live_server, page: Page, type_: str):
    open_builder(page, live_server)
    name = add_block(page, type_)
    node = page.get_by_test_id(f"block-node-{name}")
    expect(node).to_have_attribute("data-block-type", type_)
    expect(node).to_have_css("border-left-color", ACCENTS[type_])
    first, piece = TEMPLATES[type_]
    expect(page.get_by_test_id("builder-code").locator(".view-lines")).to_contain_text(first.split("(")[0])
    text = code_text(page)
    assert text.startswith(first), text
    assert piece in text, text
    expect(page.get_by_test_id("block-props")).not_to_contain_text("Sprint 4")
    expect(page.get_by_test_id("prop-wait")).to_have_count(1 if type_ == "wait" else 0)
    expect(page.get_by_test_id("prop-branch")).to_have_count(1 if type_ == "branch" else 0)


def test_container_block_has_image_and_command_but_no_code(live_server, page: Page):
    open_builder(page, live_server)
    name = add_block(page, "container")
    assert name == "conteiner"
    expect(page.get_by_test_id("builder-code")).to_contain_text("não tem código Python")
    expect(page.get_by_test_id("prop-image")).to_have_value("alpine:3.20")
    expect(page.get_by_test_id("prop-command")).to_have_value('echo "olá do contêiner"')
    expect(page.get_by_test_id("block-props")).to_contain_text("O contêiner sempre roda no Docker.")
