"""S3-05 — propriedades do bloco: tentativas, limite de tempo, executor (Local / Docker + imagem + env),
parâmetros literais (inclusive segredo) e nome. Tudo vai para a IR salva."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, open_builder, save, set_code, wait_server_ok
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def test_properties_reach_the_saved_ir(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("propriedades")
    add_block(page, "load")
    set_code(page, "def carregar(linhas, tabela, senha, opcoes=None):\n    return len(linhas)\n")

    for port, value in (
        ("linhas", "[1, 2, 3]"),
        ("tabela", "vendas_resumo"),
        ("senha", "${secret:SENHA_BANCO}"),
    ):
        page.get_by_test_id(f"prop-source-{port}").select_option("value")
        page.get_by_test_id(f"prop-value-{port}").fill(value)
    page.get_by_test_id("prop-retries").fill("3")
    page.get_by_test_id("prop-timeout").fill("120")

    # Docker sem imagem é recusado antes de salvar (S3-06), com a mensagem apontando o bloco
    page.get_by_test_id("prop-executor-docker").check()
    expect(page.get_by_test_id("problems-list")).to_contain_text(
        "bloco 'carregar': roda no Docker, mas falta a imagem."
    )
    page.get_by_test_id("builder-save").click()
    expect(page.get_by_test_id("builder-notice")).to_have_text(
        "Corrija os problemas listados antes de salvar."
    )
    page.get_by_test_id("prop-image").fill("python:3.12-slim")
    env = page.get_by_test_id("prop-env")
    env.fill("MODO=producao\nREGIAO=sul")
    env.blur()
    wait_server_ok(page)

    assert save(page) == "Versão 1 salva."
    task = client.get("/pipelines/propriedades/versions/1").json()["tasks"][0]
    assert task["retries"] == 3 and task["timeout_s"] == 120
    assert task["executor"] == {
        "kind": "docker",
        "image": "python:3.12-slim",
        "env": {"MODO": "producao", "REGIAO": "sul"},
    }
    assert task["params"] == {
        "linhas": [1, 2, 3],
        "tabela": "vendas_resumo",
        "senha": "${secret:SENHA_BANCO}",
    }
    assert task["inputs"] == {}

    # voltar para Local e limpar o limite de tempo
    page.get_by_test_id("prop-executor-local").check()
    page.get_by_test_id("prop-timeout").fill("")
    assert save(page) == "Versão 2 salva."
    task = client.get("/pipelines/propriedades/versions/2").json()["tasks"][0]
    assert task["executor"] == {"kind": "local"} and task["timeout_s"] is None


def test_value_that_looks_like_a_number_can_stay_text(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("textos")
    add_block(page, "step")
    page.get_by_test_id("prop-source-entrada").select_option("value")
    page.get_by_test_id("prop-value-entrada").fill('"0042"')
    assert save(page) == "Versão 1 salva."
    assert client.get("/pipelines/textos/versions/1").json()["tasks"][0]["params"] == {"entrada": "0042"}
