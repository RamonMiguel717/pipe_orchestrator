"""S0-40 — detalhe da pipeline: grafo React Flow somente leitura, cores por tipo, arestas e legenda."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, register_example, skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e

EXPECTED_TYPES = {
    "extrair_vendas": "extract",
    "extrair_clientes": "extract",
    "validar": "test",
    "transformar": "step",
    "carregar": "load",
    "notificar": "notify",
}


@pytest.fixture
def detail(live_server, client, page: Page, exemplo_etl) -> Page:
    register_example(client, exemplo_etl)
    open_ui(page, live_server, "/pipelines/etl_vendas")
    page.wait_for_selector("[data-testid='pipeline-graph'] .react-flow__node")
    return page


def test_graph_has_one_colored_node_per_task(detail: Page):
    for task_id, task_type in EXPECTED_TYPES.items():
        node = detail.get_by_test_id(f"task-node-{task_id}")
        expect(node).to_be_visible()
        assert node.get_attribute("data-task-type") == task_type
        expect(node).to_contain_text(task_id)
    # cores diferentes por tipo (borda do cartão)
    colors = {
        task_type: detail.get_by_test_id(f"task-node-{task_id}").evaluate(
            "el => getComputedStyle(el).borderLeftColor"
        )
        for task_id, task_type in EXPECTED_TYPES.items()
    }
    assert len(set(colors.values())) == len(colors), colors
    # tipo em pt-BR dentro do nó
    expect(detail.get_by_test_id("task-node-validar")).to_contain_text("teste")
    expect(detail.get_by_test_id("task-node-carregar")).to_contain_text("carga")


def test_graph_edges_solid_for_data_and_dashed_for_order(detail: Page):
    graph = detail.get_by_test_id("pipeline-graph")
    expect(graph.locator(".react-flow__edge.edge-data")).to_have_count(4)
    expect(graph.locator(".react-flow__edge.edge-order")).to_have_count(2)
    # arestas de dados levam o nome do parâmetro
    for label in ("vendas", "clientes", "resumo"):
        expect(graph.get_by_text(label, exact=True).first).to_be_visible()
    # a aresta de ordem é tracejada de fato (stroke-dasharray no path)
    dash = graph.locator(".react-flow__edge.edge-order .react-flow__edge-path").first.evaluate(
        "el => getComputedStyle(el).strokeDasharray"
    )
    assert dash and dash != "none", dash
    solid = graph.locator(".react-flow__edge.edge-data .react-flow__edge-path").first.evaluate(
        "el => getComputedStyle(el).strokeDasharray"
    )
    assert solid in ("none", ""), solid


def test_graph_shows_params_executor_and_legend(detail: Page):
    carregar = detail.get_by_test_id("task-node-carregar")
    expect(carregar).to_contain_text("tabela")  # parâmetro visível no nó
    expect(carregar).to_contain_text("limite 300s")
    expect(carregar).to_contain_text("local")
    expect(detail.get_by_test_id("task-node-extrair_vendas")).to_contain_text("2 tentativas extras")

    legend = detail.get_by_test_id("graph-legend")
    expect(legend).to_be_visible()
    expect(legend).to_contain_text("Legenda")
    expect(legend).to_contain_text("Dados (sólida)")
    expect(legend).to_contain_text("Ordem (tracejada)")
    for label in (
        "passo",
        "teste",
        "extração",
        "transformação",
        "carga",
        "notificação",
        "contêiner",
        "ramificação",
        "espera",
    ):
        expect(legend).to_contain_text(label)


def test_detail_shows_origin_versions_params_and_run_button(detail: Page):
    expect(detail.get_by_test_id("origin-badge").first).to_have_text("código (tags)")
    versions = detail.get_by_test_id("versions-table")
    expect(versions).to_contain_text("v1")
    expect(versions).to_contain_text("atual")
    expect(versions).to_contain_text("6")  # tarefas
    params = detail.get_by_test_id("params-table")
    expect(params).to_contain_text("tabela")
    expect(params).to_contain_text("vendas_resumo_diario")
    expect(detail.get_by_role("button", name="Executar")).to_be_enabled()
    expect(detail.get_by_text("Grafo da versão 1")).to_be_visible()
