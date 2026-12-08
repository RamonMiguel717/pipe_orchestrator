"""S3-03 — editor de código (Monaco) com realce de Python; a assinatura define as portas.
S3-11 — erro de sintaxe com a linha apontada no editor; DoR-1 — o editor vem da própria interface."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, editor, open_builder, set_code, wait_server_ok
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def test_monaco_is_served_locally_with_python_highlighting(live_server, page: Page):
    requests: list[str] = []
    page.on("request", lambda r: requests.append(r.url))
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("editor")
    add_block(page, "transform")
    ed = editor(page)
    expect(ed).to_be_visible()
    # realce: palavras-chave do Python ganham a classe de token do Monaco
    expect(ed.locator(".view-lines span.mtk6, .view-lines span.mtk8").first).to_be_visible()
    assert ed.locator(".view-lines").inner_text().replace(" ", " ").startswith("def transformar(dados):")
    # DoR-1: nenhum recurso vem de fora do servidor local (sem CDN)
    outside = [
        u for u in requests if not u.startswith(live_server.base_url) and not u.startswith(("data:", "blob:"))
    ]
    assert outside == [], outside


def test_signature_defines_the_ports(live_server, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("portas")
    name = add_block(page, "step")
    expect(page.get_by_test_id(f"port-{name}-entrada")).to_be_visible()

    set_code(page, "def passo(vendas, clientes, *, limite=10):\n    return vendas\n")
    node = page.get_by_test_id(f"block-node-{name}")
    expect(node.locator("[data-testid^='port-']")).to_have_count(3)
    expect(page.get_by_test_id("port-passo-vendas")).to_be_visible()
    expect(page.get_by_test_id("port-passo-limite")).to_contain_text("=…")  # tem valor padrão
    expect(page.get_by_test_id("port-passo-entrada")).to_have_count(0)
    # sem ligação nem valor, vendas e clientes aparecem como problema apontando o bloco
    problems = page.get_by_test_id("problems-list")
    expect(problems).to_contain_text("o parâmetro 'vendas' não tem ligação, valor nem valor padrão")
    expect(problems).to_contain_text("o parâmetro 'clientes' não tem ligação")

    # valor nas propriedades resolve
    for port, value in (("vendas", "[1, 2]"), ("clientes", '{"a": 1}')):
        page.get_by_test_id(f"prop-source-{port}").select_option("value")
        page.get_by_test_id(f"prop-value-{port}").fill(value)
    wait_server_ok(page)

    # *args não vira porta: o bloco aponta o problema
    set_code(page, "def passo(*itens):\n    return itens\n")
    expect(page.get_by_test_id("problems-list")).to_contain_text("*args e **kwargs não são aceitos")


def test_syntax_error_points_to_the_line_in_the_editor(live_server, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("com_erro")
    add_block(page, "extract")
    set_code(page, "def extrair():\n    x = [1,\n    return x\n")
    problems = page.get_by_test_id("problems-list")
    expect(problems).to_contain_text("bloco 'extrair', linha 2: erro de sintaxe", timeout=10_000)
    # a linha fica marcada no editor
    expect(editor(page).locator(".squiggly-error")).not_to_have_count(0)
    expect(page.get_by_test_id("problems-extrair")).to_contain_text("1 problema(s)")

    set_code(page, "def extrair():\n    x = [1]\n    return x\n")
    wait_server_ok(page)
    expect(page.get_by_test_id("problems-extrair")).to_have_count(0)
