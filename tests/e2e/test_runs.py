"""S0-41 / S0-42 — "Executar" cria o run e leva ao detalhe; estados por passo via SSE; logs; lista de runs."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import (
    RUN_TIMEOUT_MS,
    RUN_URL,
    open_ui,
    register_example,
    register_ir,
    run_and_wait,
    skip_without_ui,
)
from tests.integration.conftest import inline_pipeline

skip_without_ui()
pytestmark = pytest.mark.e2e

TASKS = ["extrair_vendas", "extrair_clientes", "validar", "transformar", "carregar", "notificar"]

SLOW = [
    (
        "lento",
        "step",
        "import time\ndef lento():\n    for i in range(12):\n"
        "        print(f'linha {i}', flush=True)\n        time.sleep(0.5)\n    return 'fim'\n",
        {},
    )
]


def test_run_button_creates_run_and_opens_detail_until_success(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    open_ui(page, live_server, "/pipelines/etl_vendas")
    page.get_by_test_id("run-button-etl_vendas").click()

    # S0-42: leva ao detalhe do run
    expect(page).to_have_url(RUN_URL)
    run_id = page.url.rsplit("/", 1)[-1]
    assert client.get(f"/runs/{run_id}").status_code == 200

    # S0-41: estado do run e dos passos atualizados até o fim
    expect(page.get_by_test_id("run-state")).to_have_text("Sucesso", timeout=RUN_TIMEOUT_MS)
    for task in TASKS:
        expect(page.get_by_test_id(f"task-row-{task}")).to_be_visible()
        expect(page.get_by_test_id(f"task-state-{task}")).to_have_text("Sucesso")
        expect(page.get_by_test_id(f"task-row-{task}")).to_contain_text("1/")
    # quando o run termina, o indicador "ao vivo" some
    expect(page.get_by_test_id("run-live")).to_have_count(0)

    # logs por passo (clicar num passo abre o visualizador com o log final)
    page.get_by_test_id("task-row-extrair_vendas").click()
    viewer = page.get_by_test_id("log-viewer")
    expect(viewer).to_contain_text("Logs de extrair_vendas")
    expect(page.get_by_test_id("log-body")).to_contain_text("buscando vendas...")
    expect(page.get_by_test_id("log-finished")).to_contain_text("Sucesso")

    page.get_by_test_id("task-row-carregar").click()
    expect(viewer).to_contain_text("Logs de carregar")
    expect(page.get_by_test_id("log-body")).to_contain_text("gravando")
    expect(page.get_by_test_id("log-body")).to_contain_text("vendas_resumo_diario")

    # cabeçalho do run em pt-BR
    expect(page.get_by_text("Gatilho")).to_be_visible()
    expect(page.get_by_text("Duração").first).to_be_visible()


def test_run_detail_updates_live_and_streams_logs(live_server, client, page: Page):
    register_ir(client, inline_pipeline("lento", SLOW))
    run_id = client.post("/runs", json={"pipeline": "lento"}).json()["id"]
    open_ui(page, live_server, f"/runs/{run_id}")

    # enquanto roda: badge "Executando", indicador ao vivo e linhas chegando pelo stream
    expect(page.get_by_test_id("run-state")).to_have_text("Executando", timeout=20_000)
    expect(page.get_by_test_id("run-live")).to_be_visible()
    expect(page.get_by_test_id("task-state-lento")).to_have_text("Executando", timeout=20_000)
    body = page.get_by_test_id("log-body")
    expect(body).to_contain_text("linha 0", timeout=20_000)
    expect(page.get_by_test_id("log-streaming")).to_be_visible()
    # depois: termina sozinho (SSE), com o log completo
    expect(page.get_by_test_id("run-state")).to_have_text("Sucesso", timeout=RUN_TIMEOUT_MS)
    expect(page.get_by_test_id("task-state-lento")).to_have_text("Sucesso")
    expect(body).to_contain_text("linha 11")
    expect(page.get_by_test_id("log-finished")).to_contain_text("Sucesso")
    assert body.locator(".log-line").count() >= 12


def test_runs_list_shows_runs_with_filters_and_pagination(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    first = run_and_wait(client, "etl_vendas")
    second = run_and_wait(client, "etl_vendas")
    open_ui(page, live_server, "/runs")

    table = page.get_by_test_id("runs-table")
    for header in ("Pipeline", "Estado", "Gatilho", "Início", "Duração"):
        expect(table.get_by_role("columnheader", name=header)).to_be_visible()
    for run in (first, second):
        row = page.get_by_test_id(f"run-row-{run['id']}")
        expect(row).to_contain_text("etl_vendas")
        expect(row).to_contain_text("Sucesso")
        expect(row).to_contain_text("API")
    expect(page.get_by_text("Fim da lista.")).to_be_visible()

    # filtros
    page.get_by_test_id("filter-state").select_option("FAILED")
    expect(page.get_by_text("Nenhum run encontrado.")).to_be_visible()
    page.get_by_test_id("filter-state").select_option("SUCCESS")
    expect(page.get_by_test_id(f"run-row-{first['id']}")).to_be_visible()
    page.get_by_test_id("filter-pipeline").select_option("etl_vendas")
    expect(page).to_have_url(f"{live_server.base_url}/runs?state=SUCCESS&pipeline=etl_vendas")
    expect(page.get_by_test_id(f"run-row-{second['id']}")).to_be_visible()

    # linha leva ao detalhe
    page.get_by_test_id(f"run-row-{second['id']}").get_by_role("link").first.click()
    expect(page).to_have_url(f"{live_server.base_url}/runs/{second['id']}")
    expect(page.get_by_test_id("run-state")).to_have_text("Sucesso")


def test_runs_list_load_more_uses_cursor(live_server, client, page: Page):
    quick = inline_pipeline("rapida", [("ok", "step", "def ok():\n    return 1\n", {})])
    register_ir(client, quick)
    ids = [run_and_wait(client, "rapida")["id"] for _ in range(3)]
    # página pequena para forçar o cursor: a interface pede 25 por vez, então simulamos
    # pelo cliente que a API pagina de fato e conferimos que a interface termina com "Fim da lista."
    first_page = client.get("/runs", params={"pipeline": "rapida", "limit": 2}).json()
    assert len(first_page["items"]) == 2 and first_page["next_cursor"]
    open_ui(page, live_server, "/runs?pipeline=rapida")
    for run_id in ids:
        expect(page.get_by_test_id(f"run-row-{run_id}")).to_be_visible()
    expect(page.get_by_text("Fim da lista.")).to_be_visible()
    expect(page.get_by_test_id("load-more")).to_have_count(0)
