"""S3-13 — de ponta a ponta: criar extract → test → load (load no Docker), ligar, salvar, executar,
ver sucesso e logs. A variante local roda sempre; a do Docker só com Docker disponível."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import (
    add_block,
    link,
    open_builder,
    save,
    select_block,
    set_code,
    wait_server_ok,
)
from tests.e2e.conftest import skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e

EXTRACT = 'def extrair():\n    print("lendo 3 vendas")\n    return [10, 20, 30]\n'
TEST = 'def testar(dados):\n    assert len(dados) == 3, "esperava 3 vendas"\n    print("dados conferidos")\n'
LOAD = 'def carregar(dados):\n    print(f"gravando total {sum(dados)}")\n    return len(dados)\n'


def build_and_run(page: Page, live_server, name: str, *, docker_image: str | None) -> None:
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill(name)
    add_block(page, "extract")
    set_code(page, EXTRACT)
    add_block(page, "test")
    set_code(page, TEST)
    link(page, "extrair", "testar", "dados")
    add_block(page, "load")  # já sai esperando o portão do teste
    set_code(page, LOAD)
    link(page, "extrair", "carregar", "dados")
    expect(page.get_by_test_id("gate-carregar")).to_be_visible()
    if docker_image:
        page.get_by_test_id("prop-executor-docker").check()
        page.get_by_test_id("prop-image").fill(docker_image)
    wait_server_ok(page)
    assert save(page) == "Versão 1 salva."

    page.get_by_test_id("builder-run").click()
    expect(page.get_by_test_id("builder-run-state")).to_have_text("Sucesso", timeout=180_000)
    for block in ("extrair", "testar", "carregar"):
        expect(page.get_by_test_id(f"block-node-{block}")).to_have_attribute("data-run-state", "SUCCESS")
    select_block(page, "carregar")
    expect(page.get_by_test_id("log-body")).to_contain_text("gravando total 60", timeout=15_000)
    select_block(page, "testar")
    expect(page.get_by_test_id("log-body")).to_contain_text("dados conferidos")


def test_three_blocks_end_to_end_local(live_server, client, page: Page):
    build_and_run(page, live_server, "fluxo_local", docker_image=None)
    ir = client.get("/pipelines/fluxo_local/versions/1").json()
    tasks = {t["id"]: t for t in ir["tasks"]}
    assert tasks["carregar"]["after"] == ["testar"]
    assert tasks["carregar"]["inputs"] == {"dados": "extrair"}


@pytest.mark.docker
def test_three_blocks_end_to_end_with_load_in_docker(live_server, client, page: Page):
    build_and_run(page, live_server, "fluxo_docker", docker_image="python:3.12-slim")
    ir = client.get("/pipelines/fluxo_docker/versions/1").json()
    tasks = {t["id"]: t for t in ir["tasks"]}
    assert tasks["carregar"]["executor"]["kind"] == "docker"
    assert tasks["carregar"]["executor"]["image"] == "python:3.12-slim"
