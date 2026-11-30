"""S2-16 — histórico de runs na interface.

Filtro por período (de/até, dia final incluído) e estado CANCELLED.
"""

from __future__ import annotations

import datetime as dt

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, register_ir, run_and_wait, skip_without_ui, wait_run
from tests.integration.conftest import inline_pipeline

skip_without_ui()
pytestmark = pytest.mark.e2e

QUICK = [("ok", "step", "def ok():\n    return 1\n", {})]
SLEEPY = [("dorme", "step", "import time\ndef dorme():\n    time.sleep(30)\n", {})]


def test_period_filter_includes_today_and_excludes_past_range(live_server, client, page: Page):
    register_ir(client, inline_pipeline("historico", QUICK))
    runs = [run_and_wait(client, "historico") for _ in range(2)]
    today = dt.date.today()  # o navegador roda na mesma máquina e no mesmo fuso
    open_ui(page, live_server, "/runs")

    for run in runs:
        expect(page.get_by_test_id(f"run-row-{run['id']}")).to_be_visible()

    # hoje → hoje: o "até" inclui o dia inteiro (a interface manda o dia seguinte como until)
    period = page.get_by_test_id("filter-period")
    period.get_by_label("De", exact=True).fill(today.isoformat())
    period.get_by_label("Até", exact=True).fill(today.isoformat())
    expect(page).to_have_url(f"{live_server.base_url}/runs?from={today.isoformat()}&to={today.isoformat()}")
    for run in runs:
        expect(page.get_by_test_id(f"run-row-{run['id']}")).to_be_visible()

    # só "até ontem": os runs de hoje somem
    yesterday = today - dt.timedelta(days=1)
    period.get_by_label("De", exact=True).fill("")
    period.get_by_label("Até", exact=True).fill(yesterday.isoformat())
    expect(page.get_by_text("Nenhum run encontrado.")).to_be_visible()

    # período no passado: nada
    period.get_by_label("De", exact=True).fill("2020-01-01")
    period.get_by_label("Até", exact=True).fill("2020-01-31")
    expect(page.get_by_text("Nenhum run encontrado.")).to_be_visible()
    for run in runs:
        expect(page.get_by_test_id(f"run-row-{run['id']}")).to_have_count(0)

    # só "de hoje": voltam
    period.get_by_label("Até", exact=True).fill("")
    period.get_by_label("De", exact=True).fill(today.isoformat())
    for run in runs:
        expect(page.get_by_test_id(f"run-row-{run['id']}")).to_be_visible()

    # período invertido avisa
    period.get_by_label("Até", exact=True).fill(yesterday.isoformat())
    expect(page.get_by_test_id("filter-period-inverted")).to_be_visible()

    # limpar período mostra tudo de novo
    page.get_by_test_id("filter-period-clear").click()
    expect(page).to_have_url(f"{live_server.base_url}/runs")
    for run in runs:
        expect(page.get_by_test_id(f"run-row-{run['id']}")).to_be_visible()

    # o filtro de período combina com pipeline e vem da URL ao abrir
    open_ui(page, live_server, f"/runs?pipeline=historico&from={today.isoformat()}&to={today.isoformat()}")
    expect(page.get_by_test_id("filter-from")).to_have_value(today.isoformat())
    expect(page.get_by_test_id("filter-to")).to_have_value(today.isoformat())
    expect(page.get_by_test_id(f"run-row-{runs[0]['id']}")).to_be_visible()


def test_state_filter_cancelled(live_server, client, page: Page):
    register_ir(client, inline_pipeline("historico", QUICK))
    register_ir(client, inline_pipeline("dorminhoca", SLEEPY))
    done = run_and_wait(client, "historico")
    run_id = client.post("/runs", json={"pipeline": "dorminhoca"}).json()["id"]
    r = client.post(f"/runs/{run_id}:cancel")
    assert r.status_code == 202, r.text
    cancelled = wait_run(client, run_id, timeout=20)
    assert cancelled["state"] == "CANCELLED"

    open_ui(page, live_server, "/runs")
    expect(page.get_by_test_id(f"run-row-{run_id}")).to_contain_text("Cancelado")
    expect(page.get_by_test_id(f"run-row-{done['id']}")).to_contain_text("Sucesso")

    state = page.get_by_test_id("filter-state")
    expect(state.locator("option[value='CANCELLED']")).to_have_text("Cancelado")
    state.select_option("CANCELLED")
    expect(page).to_have_url(f"{live_server.base_url}/runs?state=CANCELLED")
    row = page.get_by_test_id(f"run-row-{run_id}")
    expect(row).to_be_visible()
    expect(row.locator(".badge")).to_have_text("Cancelado")
    expect(page.get_by_test_id(f"run-row-{done['id']}")).to_have_count(0)

    # o detalhe mostra o estado final e o motivo
    row.get_by_role("link").first.click()
    expect(page.get_by_test_id("run-state")).to_have_text("Cancelado")
    expect(page.get_by_test_id("run-error")).to_contain_text("cancelado a pedido")
    expect(page.get_by_test_id("cancel-run")).to_have_count(0)


def test_run_detail_shows_duration_and_attempt_per_task(live_server, client, page: Page):
    register_ir(client, inline_pipeline("historico", QUICK))
    run = run_and_wait(client, "historico")
    open_ui(page, live_server, f"/runs/{run['id']}")
    table = page.get_by_test_id("tasks-table")
    for header in ("Tentativa", "Duração"):
        expect(table.get_by_role("columnheader", name=header)).to_be_visible()
    expect(page.get_by_test_id("task-attempt-ok")).to_have_text("1/1")
    expect(page.get_by_test_id("task-duration-ok")).not_to_have_text("—")
