"""Legibilidade do desenho do construtor (achado da demonstração do gate G3): o enquadramento automático
não encolhe os blocos abaixo de um zoom legível; desenho largo avisa como ver o resto e mantém à vista o
bloco selecionado (o recém-adicionado ou o escolhido na lista)."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, link, open_builder, select_block, settle
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e

READABLE_ZOOM = 0.7  # web/src/builder/BuilderCanvas.tsx


def zoom(page: Page) -> float:
    settle(page)
    return page.evaluate(
        r"""() => {
            const transform = document.querySelector(".react-flow__viewport").style.transform;
            const m = transform.match(/scale\(([^)]+)\)/);
            return m ? Number(m[1]) : 1;
        }"""
    )


def inside_canvas(page: Page, block: str) -> bool:
    canvas = page.get_by_test_id("builder-canvas").bounding_box()
    node = page.get_by_test_id(f"block-node-{block}").bounding_box()
    assert canvas and node
    return node["x"] >= canvas["x"] and node["x"] + node["width"] <= canvas["x"] + canvas["width"]


def test_five_blocks_fit_readable(live_server, page: Page):
    open_builder(page, live_server)
    for type_ in ("extract", "test", "transform", "load", "notify"):
        add_block(page, type_)
    link(page, "extrair", "testar", "dados")
    link(page, "extrair", "transformar", "dados")
    link(page, "transformar", "carregar", "dados")
    assert zoom(page) >= 0.8
    for block in ("extrair", "notificar"):
        assert inside_canvas(page, block), block
    expect(page.get_by_test_id("builder-canvas-wide")).to_have_count(0)
    # o tipo continua indicado: cor, ícone e dica no nome
    expect(page.get_by_test_id("block-node-testar").locator(".block-node-name")).to_have_attribute(
        "title", "testar (teste)"
    )


def test_long_chain_keeps_readable_zoom_and_follows_selection(live_server, page: Page):
    open_builder(page, live_server)
    prev = add_block(page, "extract")
    for _ in range(9):
        name = add_block(page, "step")
        page.get_by_test_id("prop-source-entrada").select_option(f"block:{prev}")
        prev = name
    assert zoom(page) == pytest.approx(READABLE_ZOOM, abs=0.01)
    expect(page.get_by_test_id("builder-canvas-wide")).to_contain_text("arraste o fundo para ver o resto")
    # o bloco recém-adicionado (selecionado) fica à vista, mesmo no fim de um desenho largo
    assert inside_canvas(page, prev)
    assert not inside_canvas(page, "extrair")

    # escolher na lista um bloco fora da vista traz o bloco para dentro do desenho
    select_block(page, "extrair")
    settle(page)
    assert inside_canvas(page, "extrair")

    # o botão de enquadrar ainda mostra tudo, mesmo pequeno
    page.get_by_role("button", name="Ajustar à tela").click()
    assert zoom(page) < READABLE_ZOOM
    assert inside_canvas(page, "extrair") and inside_canvas(page, prev)
