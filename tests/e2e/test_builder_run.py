"""S3-09 — executar a partir do construtor e acompanhar o run na mesma tela, com o estado de cada bloco."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, link, open_builder, save, select_block, set_code
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def node(page: Page, block: str):
    return page.get_by_test_id(f"block-node-{block}")


def test_run_from_the_builder_colors_each_block_live(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("rodar_aqui")
    add_block(page, "extract")
    set_code(page, 'def extrair():\n    print("lendo")\n    return [1, 2, 3]\n')
    add_block(page, "transform")
    set_code(
        page,
        "import time\n\n\ndef transformar(dados):\n    time.sleep(3)\n"
        '    print(f"somando {len(dados)} itens")\n    return sum(dados)\n',
    )
    link(page, "extrair", "transformar", "dados")

    # com mudança não salva, executar fica desligado (roda sempre a versão salva)
    run = page.get_by_test_id("builder-run")
    expect(run).to_have_count(0)  # pipeline nova: ainda não existe no servidor
    assert save(page) == "Versão 1 salva."
    expect(run).to_be_enabled()

    run.click()
    expect(page.get_by_test_id("builder-run-panel")).to_be_visible()
    # em tempo real: o bloco lento aparece executando antes de terminar
    expect(node(page, "transformar")).to_have_attribute("data-run-state", "RUNNING", timeout=20_000)
    expect(node(page, "extrair")).to_have_attribute("data-run-state", "SUCCESS")
    expect(page.get_by_test_id("run-state-transformar")).to_be_visible()
    expect(node(page, "transformar")).to_have_attribute("data-run-state", "SUCCESS", timeout=30_000)
    expect(page.get_by_test_id("builder-run-state")).to_have_text("Sucesso")

    # o log do bloco selecionado aparece no painel do run
    select_block(page, "transformar")
    expect(page.get_by_test_id("log-body")).to_contain_text("somando 3 itens", timeout=10_000)
    select_block(page, "extrair")
    expect(page.get_by_test_id("log-body")).to_contain_text("lendo")

    runs = client.get("/runs", params={"pipeline": "rodar_aqui"}).json()
    items = runs["items"] if isinstance(runs, dict) else runs
    assert [r["state"] for r in items] == ["SUCCESS"]

    # mexer de novo desliga o botão até salvar
    add_block(page, "notify")
    expect(run).to_be_disabled()
    expect(run).to_have_attribute("title", "Salve as mudanças antes de executar.")


def test_failed_block_is_marked_and_explained(live_server, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("rodar_falha")
    add_block(page, "extract")
    set_code(page, "def extrair():\n    return []\n")
    add_block(page, "test")
    link(page, "extrair", "testar", "dados")
    assert save(page) == "Versão 1 salva."

    page.get_by_test_id("builder-run").click()
    expect(node(page, "testar")).to_have_attribute("data-run-state", "FAILED", timeout=30_000)
    expect(page.get_by_test_id("builder-run-state")).to_have_text("Falhou")
    select_block(page, "testar")
    expect(page.get_by_test_id("log-body")).to_contain_text("nenhum dado recebido", timeout=10_000)
