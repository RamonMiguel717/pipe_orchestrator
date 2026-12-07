"""Página Operação: as operações do pipeorc-menu.cmd feitas pela interface.

Reiniciar e atualizar nunca criam o processo de manutenção de verdade aqui: ele esperaria o "servidor" sair,
e o servidor destes testes roda dentro do próprio pytest.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from pipeorc import maintenance
from pipeorc.server.api.v1 import system as system_api
from tests.e2e.conftest import (
    RUN_TIMEOUT_MS,
    RUN_URL,
    open_ui,
    register_example,
    run_and_wait,
    skip_without_ui,
)

skip_without_ui()
pytestmark = pytest.mark.e2e


@pytest.fixture
def spawned(monkeypatch):
    calls: list[str] = []

    def fake_spawn(action, **kwargs):
        calls.append(action)
        maintenance.write_state(kwargs["home"], replace=True, action=action, state="running", helper_pid=None)
        return 4242

    monkeypatch.setattr(maintenance, "spawn", fake_spawn)
    return calls


def test_menu_leads_to_the_page_with_every_operation(ui: Page, live_server):
    ui.get_by_test_id("nav-system").click()
    expect(ui).to_have_url(f"{live_server.base_url}/system")
    menu = ui.get_by_test_id("ops-menu")
    for label in ("Registrar ou atualizar", "Rodar e acompanhar", "Runs recentes", "Diagnóstico", "Servidor"):
        expect(menu).to_contain_text(label)
    for section in ("registrar", "rodar", "runs", "diagnostico", "servidor"):
        expect(ui.get_by_test_id(f"ops-{section}")).to_be_visible()


def test_pipelines_page_points_to_the_register_form(ui: Page, live_server):
    ui.get_by_test_id("pipelines-register").click()
    expect(ui).to_have_url(f"{live_server.base_url}/system#registrar")
    expect(ui.get_by_test_id("register-path")).to_be_visible()


def test_registers_a_file_by_its_path_then_again_from_the_known_list(
    live_server, client, page: Page, exemplo_etl
):
    open_ui(page, live_server, "/system")
    # como o "Copiar como caminho" do Windows entrega: entre aspas
    page.get_by_test_id("register-path").fill(f'"{exemplo_etl}"')
    page.get_by_test_id("register-submit").click()

    result = page.get_by_test_id("register-result-etl_vendas")
    expect(result).to_be_visible()
    expect(result).to_contain_text("registrada como versão 1")
    assert [p["name"] for p in client.get("/pipelines").json()] == ["etl_vendas"]

    # o arquivo passa a aparecer na lista, e "Registrar de novo" não cria versão sem mudança
    page.get_by_test_id("register-again-etl_vendas.py").click()
    expect(page.get_by_test_id("register-result-etl_vendas")).to_contain_text("sem mudanças")
    assert client.get("/pipelines/etl_vendas").json()["latest_version"] == 1


def test_register_error_shows_what_python_said(live_server, page: Page, tmp_path):
    broken = tmp_path / "quebrada.py"
    broken.write_text("import modulo_que_nao_existe\n", encoding="utf-8")
    open_ui(page, live_server, "/system")
    page.get_by_test_id("register-path").fill(str(broken))
    page.get_by_test_id("register-submit").click()
    error = page.get_by_test_id("register-error")
    expect(error).to_contain_text("quebrada.py")
    expect(error).to_contain_text("ModuleNotFoundError")

    page.get_by_test_id("register-path").fill(str(tmp_path / "nao_existe.py"))
    page.get_by_test_id("register-submit").click()
    expect(page.get_by_test_id("register-error")).to_contain_text("não encontr")


def test_runs_the_chosen_pipeline_and_follows_it(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    open_ui(page, live_server, "/system")
    expect(page.get_by_test_id("run-select")).to_have_value("etl_vendas")
    page.get_by_test_id("ops-rodar").get_by_test_id("run-button-etl_vendas").click()
    expect(page).to_have_url(RUN_URL)
    expect(page.get_by_test_id("run-state")).to_have_text("Sucesso", timeout=RUN_TIMEOUT_MS)


def test_recent_runs_are_listed(live_server, client, page: Page, exemplo_etl):
    register_example(client, exemplo_etl)
    run = run_and_wait(client, "etl_vendas")
    open_ui(page, live_server, "/system")
    table = page.get_by_test_id("ops-runs-table")
    expect(table).to_contain_text("etl_vendas")
    expect(table).to_contain_text("Sucesso")
    table.get_by_role("link").first.click()
    expect(page).to_have_url(f"{live_server.base_url}/runs/{run['id']}")


def test_diagnostics_run_on_demand(live_server, page: Page, monkeypatch):
    monkeypatch.setattr(system_api, "docker_ready", lambda checks: False)
    open_ui(page, live_server, "/system")
    expect(page.get_by_test_id("doctor-table")).to_have_count(0)
    page.get_by_test_id("doctor-run").click()
    for name in ("python", "data_dir", "port", "docker", "server", "token"):
        expect(page.get_by_test_id(f"doctor-row-{name}")).to_be_visible()
    expect(page.get_by_test_id("doctor-row-server")).to_have_attribute("data-status", "ok")
    expect(page.get_by_test_id("doctor-clean")).to_have_count(0)


def test_restart_asks_first_and_then_waits_for_the_new_server(live_server, client, page: Page, spawned):
    open_ui(page, live_server, "/system")
    page.get_by_test_id("server-restart").click()
    dialog = page.get_by_test_id("server-restart-dialog")
    expect(dialog).to_be_visible()

    # desistir não faz nada
    dialog.get_by_test_id("dialog-dismiss").click()
    expect(dialog).to_have_count(0)
    assert spawned == [] and client.get("/health").status_code == 200

    page.get_by_test_id("server-restart").click()
    page.get_by_test_id("dialog-confirm").click()
    waiting = page.get_by_test_id("server-waiting")
    expect(waiting).to_be_visible()
    expect(waiting).to_have_attribute("data-action", "restart")
    assert spawned == ["restart"]


def test_update_is_offered_from_a_checkout_and_goes_through_the_helper(live_server, page: Page, spawned):
    open_ui(page, live_server, "/system")
    page.get_by_test_id("server-update").click()
    expect(page.get_by_test_id("server-update-dialog")).to_be_visible()
    page.get_by_test_id("dialog-confirm").click()
    expect(page.get_by_test_id("server-waiting")).to_have_attribute("data-action", "update")
    assert spawned == ["update"]


def test_stop_ends_the_server_and_says_how_to_start_it_again(live_server, page: Page):
    open_ui(page, live_server, "/system")
    page.get_by_test_id("server-stop").click()
    expect(page.get_by_test_id("server-stop-dialog")).to_be_visible()
    page.get_by_test_id("dialog-confirm").click()
    stopped = page.get_by_test_id("server-stopped")
    expect(stopped).to_be_visible(timeout=30_000)
    expect(stopped).to_contain_text("pipeorc server start --detach")
    expect(stopped).to_contain_text("pipeorc-menu.cmd")
