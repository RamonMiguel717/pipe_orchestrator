"""S4-01 — página "Visão geral" (primeiro item do menu e destino de `/`): taxa de sucesso, p50/p95, fila e
último run por pipeline, mais os últimos runs com falha com link; o detalhe da pipeline ganha o mesmo
quadro (DoR-15)."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, skip_without_ui
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

skip_without_ui()
pytestmark = pytest.mark.e2e

OK = "def a():\n    return 1\n"
FAIL = "def a():\n    raise RuntimeError('quebrou')\n"


def test_overview_shows_metrics_and_recent_failures(live_server, client, page: Page):
    register_ir(client, inline_pipeline("boa", [("a", "step", OK, {})]))
    register_ir(client, inline_pipeline("ruim", [("a", "step", FAIL, {})]))
    register_ir(client, inline_pipeline("mista", [("a", "step", OK, {})]))
    for _ in range(2):
        run_and_wait(client, "boa")
    failed = run_and_wait(client, "ruim")
    assert failed["state"] == "FAILED"

    page.set_default_timeout(15_000)
    open_ui(page, live_server, "/")
    expect(page).to_have_url(re.compile(r"/overview$"))
    nav = page.get_by_role("navigation", name="principal").get_by_role("link")
    expect(nav.first).to_have_text("Visão geral")
    expect(page.get_by_test_id("nav-overview")).to_have_class(re.compile(r"\bactive\b"))
    expect(page.get_by_role("heading", name="Visão geral")).to_be_visible()

    expect(page.get_by_test_id("overview-row-boa")).to_contain_text("100%")
    expect(page.get_by_test_id("overview-row-ruim")).to_contain_text("0%")
    expect(page.get_by_test_id("metric-rate-boa")).to_have_attribute(
        "title", "2 de 2 com sucesso (0 cancelado(s) fora da conta)"
    )
    expect(page.get_by_test_id("overview-row-mista")).to_contain_text("Nunca executada")
    expect(page.get_by_test_id("overview-queued-boa")).to_have_text("0")

    failures = page.get_by_test_id("overview-failures")
    expect(failures.locator("li")).to_have_count(1)
    item = page.get_by_test_id(f"overview-failure-{failed['id']}")
    expect(item).to_contain_text("ruim")
    expect(item).to_contain_text("tarefa(s) com falha: a")
    item.get_by_role("link").click()
    expect(page).to_have_url(re.compile(rf"/runs/{failed['id']}$"))

    # um run novo atualiza a página sem recarregar
    open_ui(page, live_server, "/overview")
    expect(page.get_by_test_id("overview-row-mista")).to_contain_text("Nunca executada")
    run_and_wait(client, "mista")
    expect(page.get_by_test_id("overview-row-mista")).to_contain_text("100%", timeout=20_000)


def test_pipeline_detail_has_the_metrics_card(live_server, client, page: Page):
    register_ir(client, inline_pipeline("boa", [("a", "step", OK, {})]))
    page.set_default_timeout(15_000)
    open_ui(page, live_server, "/pipelines/boa")
    expect(page.get_by_test_id("metrics-empty")).to_be_visible()
    run_and_wait(client, "boa")
    expect(page.get_by_test_id("pipeline-metrics")).to_contain_text("100%", timeout=20_000)
    expect(page.get_by_test_id("pipeline-metrics")).to_contain_text("Sobre os últimos 1 runs terminados")
