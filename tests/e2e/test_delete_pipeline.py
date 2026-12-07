"""Pedido do PO: botão "Excluir pipeline" no detalhe da pipeline."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, register_ir, run_and_wait, skip_without_ui
from tests.integration.conftest import inline_pipeline

skip_without_ui()
pytestmark = pytest.mark.e2e

QUICK = [("oi", "step", "def oi():\n    return 1\n", {})]
SLEEPY = [("dorme", "step", "import time\ndef dorme():\n    time.sleep(30)\n    return 1\n", {})]


def test_delete_button_removes_pipeline_and_returns_to_list(live_server, client, page: Page):
    register_ir(client, inline_pipeline("descartavel", QUICK))
    register_ir(client, inline_pipeline("fica", QUICK))
    run_and_wait(client, "descartavel")
    open_ui(page, live_server, "/pipelines/descartavel")

    button = page.get_by_test_id("delete-pipeline")
    expect(button).to_have_accessible_name("Excluir pipeline")

    # "Voltar" fecha o diálogo sem excluir
    button.click()
    dialog = page.get_by_test_id("delete-pipeline-dialog")
    expect(dialog).to_contain_text("Excluir a pipeline descartavel?")
    expect(dialog).to_contain_text("O arquivo .py não é apagado")
    dialog.get_by_role("button", name="Voltar").click()
    expect(dialog).to_have_count(0)
    assert client.get("/pipelines/descartavel").status_code == 200

    button.click()
    page.get_by_test_id("delete-pipeline-dialog").get_by_role("button", name="Sim, excluir").click()
    expect(page).to_have_url(f"{live_server.base_url}/pipelines")
    expect(page.get_by_role("link", name="fica", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="descartavel", exact=True)).to_have_count(0)
    assert client.get("/pipelines/descartavel").status_code == 404


def test_delete_refused_while_run_is_active_shows_reason(live_server, client, page: Page):
    register_ir(client, inline_pipeline("ocupada", SLEEPY))
    run_id = client.post("/runs", json={"pipeline": "ocupada"}).json()["id"]
    open_ui(page, live_server, "/pipelines/ocupada")

    page.get_by_test_id("delete-pipeline").click()
    dialog = page.get_by_test_id("delete-pipeline-dialog")
    dialog.get_by_role("button", name="Sim, excluir").click()
    expect(page.get_by_test_id("delete-pipeline-error")).to_contain_text("Cancele ou espere terminar")
    expect(dialog).to_be_visible()
    assert client.get("/pipelines/ocupada").status_code == 200
    client.post(f"/runs/{run_id}:cancel")
