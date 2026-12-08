"""S3-08 — salvar no construtor cria versões (só quando o conteúdo muda) e a tela compara duas delas."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, link, open_builder, save, select_block, set_code
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def test_each_change_is_a_version_and_any_two_can_be_compared(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("versoes")
    add_block(page, "extract")
    set_code(page, "def extrair():\n    return [1, 2, 3]\n")
    add_block(page, "transform")
    link(page, "extrair", "transformar", "dados")
    assert save(page) == "Versão 1 salva."
    # só uma versão: nada para comparar ainda
    expect(page.get_by_test_id("versions-list").locator("li")).to_have_count(1)
    expect(page.get_by_test_id("diff-from")).to_have_count(0)

    # salvar de novo sem mudar nada não cria versão
    assert save(page) == "Nada mudou desde a versão 1."

    # mudar um bloco e adicionar outro: versão 2
    select_block(page, "transformar")
    set_code(page, "def transformar(dados):\n    return sum(dados)\n")
    add_block(page, "load")
    page.get_by_test_id("prop-source-dados").select_option("block:transformar")
    assert save(page) == "Versão 2 salva."
    expect(page.get_by_test_id("versions-list").locator("li")).to_have_count(2)
    expect(page.get_by_test_id("versions-list")).to_contain_text("v2")

    page.get_by_test_id("diff-from").select_option("1")
    page.get_by_test_id("diff-to").select_option("2")
    expect(page.get_by_test_id("diff-added")).to_contain_text("carregar")
    expect(page.get_by_test_id("diff-changed")).to_contain_text("transformar")
    expect(page.get_by_test_id("diff-removed")).to_contain_text("nenhum")

    # no sentido contrário, o bloco novo aparece como removido
    page.get_by_test_id("diff-from").select_option("2")
    page.get_by_test_id("diff-to").select_option("1")
    expect(page.get_by_test_id("diff-removed")).to_contain_text("carregar")
    expect(page.get_by_test_id("diff-added")).to_contain_text("nenhum")

    # a mesma versão dos dois lados
    page.get_by_test_id("diff-to").select_option("2")
    expect(page.get_by_test_id("versions-diff")).to_contain_text("As duas versões são iguais.")

    # o que foi salvo: origem builder e código inline, pelo mesmo registro das tags
    pipeline = client.get("/pipelines/versoes").json()
    assert pipeline["source_kind"] == "builder" and pipeline["latest_version"] == 2
    ir = client.get("/pipelines/versoes/versions/2").json()
    assert ir["pipeline"]["source"]["kind"] == "builder"
    assert {t["code"]["kind"] for t in ir["tasks"]} == {"inline"}
    assert [t["id"] for t in ir["tasks"]] == ["carregar", "extrair", "transformar"]
