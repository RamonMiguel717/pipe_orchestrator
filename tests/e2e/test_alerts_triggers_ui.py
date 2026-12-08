"""S4-02 e S4-11 na interface: quadros "Alertas" e "Gatilhos" no detalhe da pipeline; o run mostra os
alertas enviados e qual run o disparou."""

from __future__ import annotations

import re

import httpx
import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, skip_without_ui
from tests.helpers.http_receiver import Receiver
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait, wait_run

skip_without_ui()
pytestmark = pytest.mark.e2e

OK = "def a():\n    return 1\n"
FAIL = "def a():\n    raise RuntimeError('quebrou')\n"


def test_alerts_card_adds_tests_and_shows_deliveries(live_server, client, page: Page):
    register_ir(client, inline_pipeline("ruim", [("a", "step", FAIL, {})]))
    page.set_default_timeout(15_000)
    open_ui(page, live_server, "/pipelines/ruim")
    expect(page.get_by_test_id("alerts-empty")).to_be_visible()

    with Receiver() as hook:
        form = page.get_by_test_id("alert-form")
        form.get_by_label("Canal").select_option("webhook")
        form.get_by_label("Destino").fill(hook.url)
        form.get_by_role("button", name="Adicionar alerta").click()
        row = page.get_by_test_id("alerts-table").locator("tbody tr")
        expect(row).to_have_count(1)
        expect(row).to_contain_text(hook.url)
        row.get_by_role("button", name="Testar").click()
        expect(page.get_by_test_id("alert-test-result")).to_have_text("Teste enviado.")
        assert hook.received[0]["json"]["test"] is True

        failed = run_and_wait(client, "ruim")
        open_ui(page, live_server, f"/runs/{failed['id']}")
        alerts = page.get_by_test_id("run-alerts")
        expect(alerts).to_contain_text("webhook")
        expect(alerts).to_contain_text("enviado")

    open_ui(page, live_server, "/pipelines/ruim")
    form = page.get_by_test_id("alert-form")
    form.get_by_label("Canal").select_option("email")
    form.get_by_label("Destino").fill("isso-nao-e-email")
    form.get_by_role("button", name="Adicionar alerta").click()
    expect(page.get_by_role("alert").filter(has_text="isso-nao-e-email")).to_be_visible()


def test_triggers_card_webhook_and_chaining(live_server, client, page: Page):
    register_ir(client, inline_pipeline("origem", [("a", "step", OK, {})]))
    register_ir(client, inline_pipeline("destino", [("a", "step", OK, {})]))
    page.set_default_timeout(15_000)
    open_ui(page, live_server, "/pipelines/destino")
    expect(page.get_by_test_id("triggers-empty")).to_be_visible()

    page.get_by_test_id("trigger-new-webhook").click()
    shown = page.get_by_test_id("trigger-new-url")
    expect(shown).to_contain_text("o token não será mostrado de novo")
    url = shown.locator("code").inner_text()
    assert re.fullmatch(rf"{re.escape(live_server.base_url)}/api/v1/hooks/destino/ph_[A-Za-z0-9_-]+", url)
    table = page.get_by_test_id("triggers-table")
    expect(table).to_contain_text("/api/v1/hooks/destino/***")
    assert "ph_" not in table.inner_text()
    r = httpx.post(url, json={})
    assert r.status_code == 202
    assert wait_run(client, r.json()["run_id"])["trigger"] == "webhook"

    form = page.get_by_test_id("trigger-after-form")
    form.get_by_label("Rodar ao concluir").select_option("origem")
    form.get_by_role("button", name="Adicionar gatilho").click()
    expect(table).to_contain_text("Quando origem terminar com sucesso")

    upstream = run_and_wait(client, "origem")
    items: list[dict] = []
    for _ in range(100):
        items = [
            i
            for i in client.get("/runs", params={"pipeline": "destino"}).json()["items"]
            if i["parent_run_id"]
        ]
        if items:
            break
        page.wait_for_timeout(100)
    assert items, "o encadeamento não disparou"
    open_ui(page, live_server, f"/runs/{items[0]['id']}")
    parent = page.get_by_test_id("run-parent")
    expect(parent).to_contain_text("outra pipeline: run")
    parent.get_by_role("link").click()
    expect(page).to_have_url(re.compile(rf"/runs/{upstream['id']}$"))

    open_ui(page, live_server, "/pipelines/origem")
    page.get_by_test_id("trigger-after-form").get_by_label("Rodar ao concluir").select_option("destino")
    page.get_by_test_id("trigger-after-form").get_by_role("button", name="Adicionar gatilho").click()
    expect(page.get_by_test_id("trigger-error")).to_contain_text("fecha um ciclo")
