"""S2-01 / S2-02 — agendamentos na interface: criar com prévia ao vivo, validar o cron em pt-BR,
habilitar/desabilitar, editar, excluir, e o agendamento vindo do `schedule=` do código."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, register_example, register_ir, skip_without_ui
from tests.integration.conftest import inline_pipeline

skip_without_ui()
pytestmark = pytest.mark.e2e

QUICK = [("ok", "step", "def ok():\n    return 1\n", {})]


def _schedules(client, pipeline: str) -> list[dict]:
    r = client.get("/schedules", params={"pipeline": pipeline})
    assert r.status_code == 200, r.text
    return r.json()


def test_create_schedule_through_form_with_live_preview(live_server, client, page: Page):
    register_ir(client, inline_pipeline("agendavel", QUICK))
    open_ui(page, live_server, "/pipelines/agendavel")

    card = page.get_by_test_id("schedules")
    expect(page.get_by_test_id("schedules-empty")).to_be_visible()
    expect(page.get_by_test_id("pipeline-next-fire")).to_have_text("—")

    page.get_by_test_id("schedule-new").click()
    form = page.get_by_test_id("schedule-form")
    expect(form).to_be_visible()
    submit = form.get_by_test_id("schedule-submit")
    expect(submit).to_be_disabled()  # sem cron ainda

    # cron digitado → prévia dos próximos 3 disparos vinda do servidor
    form.get_by_label("Expressão cron").fill("*/5 * * * *")
    preview = form.get_by_test_id("schedule-preview-list")
    expect(preview.locator("li")).to_have_count(3)
    expect(form.get_by_test_id("schedule-preview")).to_contain_text("Próximos disparos")
    expect(submit).to_be_enabled()

    # fuso e políticas, com explicação curta em pt-BR
    form.get_by_label("Fuso horário", exact=True).select_option("America/Sao_Paulo")
    form.get_by_label("Disparos perdidos (servidor desligado)").select_option("run_once")
    expect(form).to_contain_text("roda um único run de recuperação")
    form.get_by_label("Se o run anterior ainda estiver rodando").select_option("queue")
    expect(form).to_contain_text("espera na fila")
    expect(preview.locator("li")).to_have_count(3)
    submit.click()

    # aparece na lista com origem "manual", próximos disparos e políticas
    expect(form).to_have_count(0)
    item = card.locator("li.schedule-item[data-source='manual']")
    expect(item).to_have_count(1)
    expect(item.get_by_test_id("schedule-cron-text")).to_have_text("*/5 * * * *")
    expect(item.get_by_test_id("schedule-source")).to_have_text("manual")
    expect(item.get_by_test_id("schedule-upcoming").locator("li")).to_have_count(3)
    expect(item).to_contain_text("America/Sao_Paulo")
    expect(item.get_by_test_id("schedule-missed-text")).to_contain_text("Executar uma vez")
    expect(item.get_by_test_id("schedule-overlap-text")).to_have_text("Enfileirar")
    expect(item.get_by_test_id("schedule-toggle")).to_be_checked()
    # o cabeçalho mostra o próximo disparo
    expect(page.get_by_test_id("pipeline-next-fire")).not_to_have_text("—")
    expect(page.get_by_test_id("pipeline-schedules-enabled")).to_have_text("1")

    [created] = _schedules(client, "agendavel")
    assert created["cron"] == "*/5 * * * *" and created["source"] == "manual" and created["enabled"]
    assert created["timezone"] == "America/Sao_Paulo"
    assert created["missed_policy"] == "run_once" and created["overlap_policy"] == "queue"

    # a lista de pipelines mostra o próximo disparo na coluna de agendamento
    page.get_by_role("link", name="Pipelines").first.click()
    expect(page.get_by_test_id("pipeline-next-fire-agendavel")).not_to_have_text("—")
    expect(page.get_by_test_id("pipeline-schedule-agendavel")).to_contain_text("1 agendamento")


def test_invalid_cron_shows_ptbr_error_and_blocks_submit(live_server, client, page: Page):
    register_ir(client, inline_pipeline("agendavel", QUICK))
    open_ui(page, live_server, "/pipelines/agendavel")
    page.get_by_test_id("schedule-new").click()
    form = page.get_by_test_id("schedule-form")
    submit = form.get_by_test_id("schedule-submit")

    form.get_by_label("Expressão cron").fill("isso não é cron")
    error = form.get_by_test_id("schedule-preview-error")
    expect(error).to_contain_text("Expressão cron inválida")
    expect(error).to_contain_text("5 campos")
    expect(submit).to_be_disabled()

    # seis campos também é inválido (o servidor aceita só 5)
    form.get_by_label("Expressão cron").fill("0 0 6 * * *")
    expect(error).to_contain_text("'0 0 6 * * *'")  # a mensagem do servidor cita a expressão
    expect(submit).to_be_disabled()

    # corrigido: a prévia volta e o botão libera
    form.get_by_label("Expressão cron").fill("0 6 * * *")
    expect(form.get_by_test_id("schedule-preview-list").locator("li")).to_have_count(3)
    expect(submit).to_be_enabled()

    # fuso digitado à mão também é validado pelo servidor
    form.get_by_label("Fuso horário", exact=True).select_option("__other__")
    form.get_by_label("Nome do fuso horário (IANA)").fill("Marte/Base_Alfa")
    expect(error).to_contain_text("Fuso horário desconhecido")
    expect(submit).to_be_disabled()
    form.get_by_label("Nome do fuso horário (IANA)").fill("Europe/Lisbon")
    expect(form.get_by_test_id("schedule-preview-list").locator("li")).to_have_count(3)
    expect(submit).to_be_enabled()

    # nada foi criado enquanto estava inválido
    assert _schedules(client, "agendavel") == []
    form.get_by_role("button", name="Cancelar").click()
    expect(form).to_have_count(0)
    assert _schedules(client, "agendavel") == []


def test_toggle_edit_and_delete_schedule(live_server, client, page: Page):
    register_ir(client, inline_pipeline("agendavel", QUICK))
    r = client.post("/schedules", json={"pipeline": "agendavel", "cron": "0 6 * * *"})
    assert r.status_code == 201, r.text
    schedule_id = r.json()["id"]
    open_ui(page, live_server, "/pipelines/agendavel")

    item = page.get_by_test_id(f"schedule-{schedule_id}")
    toggle = item.get_by_test_id("schedule-toggle")
    expect(toggle).to_be_checked()
    expect(item.get_by_test_id("schedule-upcoming").locator("li")).to_have_count(3)

    # desabilitar: some a prévia, a API registra, o cabeçalho fica sem próximo disparo
    toggle.click()
    expect(item).to_have_attribute("data-enabled", "false")
    expect(toggle).not_to_be_checked()
    expect(item.get_by_test_id("schedule-upcoming")).to_contain_text("Desabilitado")
    expect(page.get_by_test_id("pipeline-next-fire")).to_have_text("—")
    assert client.get(f"/schedules/{schedule_id}").json()["enabled"] is False

    # habilitar de novo
    toggle.click()
    expect(item).to_have_attribute("data-enabled", "true")
    expect(item.get_by_test_id("schedule-upcoming").locator("li")).to_have_count(3)
    expect(page.get_by_test_id("pipeline-next-fire")).not_to_have_text("—")
    assert client.get(f"/schedules/{schedule_id}").json()["enabled"] is True

    # editar o cron e a política de perdidos (com limite de recuperações)
    item.get_by_test_id("schedule-edit").click()
    edit = item.get_by_test_id("schedule-edit-form")
    expect(edit.get_by_label("Expressão cron")).to_have_value("0 6 * * *")
    expect(edit.get_by_test_id("schedule-definition-warning")).to_have_count(0)  # manual: sem aviso
    edit.get_by_label("Expressão cron").fill("30 7 * * 1-5")
    edit.get_by_label("Disparos perdidos (servidor desligado)").select_option("run_all")
    edit.get_by_label("Limite de recuperações").fill("3")
    expect(edit.get_by_test_id("schedule-preview-list").locator("li")).to_have_count(3)
    edit.get_by_test_id("schedule-submit").click()
    expect(edit).to_have_count(0)
    expect(item.get_by_test_id("schedule-cron-text")).to_have_text("30 7 * * 1-5")
    expect(item.get_by_test_id("schedule-missed-text")).to_contain_text("Executar todos")
    saved = client.get(f"/schedules/{schedule_id}").json()
    assert (
        saved["cron"] == "30 7 * * 1-5" and saved["missed_policy"] == "run_all" and saved["max_catchup"] == 3
    )

    # excluir pede confirmação; "Voltar" não exclui
    item.get_by_test_id("schedule-delete").click()
    dialog = page.get_by_test_id("schedule-delete-dialog")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("Excluir este agendamento?")
    dialog.get_by_role("button", name="Voltar").click()
    expect(dialog).to_have_count(0)
    expect(item).to_be_visible()

    item.get_by_test_id("schedule-delete").click()
    page.get_by_test_id("schedule-delete-dialog").get_by_role("button", name="Excluir").click()
    expect(item).to_have_count(0)
    expect(page.get_by_test_id("schedules-empty")).to_be_visible()
    assert _schedules(client, "agendavel") == []
    assert client.get(f"/schedules/{schedule_id}").status_code == 404


def test_schedule_from_code_shows_codigo_origin_and_can_be_disabled(
    live_server, client, page: Page, exemplo_etl
):
    result = register_example(client, exemplo_etl)  # @pipeline(schedule="0 6 * * *")
    schedule_id = result["schedule"]["id"]
    open_ui(page, live_server, "/pipelines/etl_vendas")

    item = page.get_by_test_id(f"schedule-{schedule_id}")
    expect(item).to_have_attribute("data-source", "definition")
    expect(item.get_by_test_id("schedule-source")).to_have_text("código")
    expect(item.get_by_test_id("schedule-cron-text")).to_have_text("0 6 * * *")
    expect(item.get_by_test_id("schedule-toggle")).to_be_checked()  # criado habilitado (decisão S2-02)
    expect(item).to_contain_text("schedule=")
    expect(item.get_by_test_id("schedule-upcoming").locator("li")).to_have_count(3)
    expect(page.get_by_test_id("pipeline-next-fire")).not_to_have_text("—")

    # editar avisa que o próximo registro do código sobrescreve o cron
    item.get_by_test_id("schedule-edit").click()
    warning = item.get_by_test_id("schedule-definition-warning")
    expect(warning).to_be_visible()
    expect(warning).to_contain_text("próximo registro do código vai sobrescrevê-lo")
    item.get_by_test_id("schedule-edit-form").get_by_role("button", name="Cancelar").click()

    # pode ser desabilitado pela interface, e continua desabilitado depois de um novo registro
    item.get_by_test_id("schedule-toggle").click()
    expect(item).to_have_attribute("data-enabled", "false")
    assert client.get(f"/schedules/{schedule_id}").json()["enabled"] is False
    register_example(client, exemplo_etl)
    page.reload()
    item = page.get_by_test_id(f"schedule-{schedule_id}")
    expect(item).to_have_attribute("data-enabled", "false")
    expect(page.get_by_test_id("pipeline-next-fire")).to_have_text("—")

    # na lista de pipelines: cron do código e "—" como próximo disparo (desabilitado)
    open_ui(page, live_server, "/pipelines", with_token=False)
    cell = page.get_by_test_id("pipeline-schedule-etl_vendas")
    expect(cell).to_contain_text("0 6 * * *")
    expect(page.get_by_test_id("pipeline-next-fire-etl_vendas")).to_have_text("—")


def test_max_parallel_runs_can_be_edited(live_server, client, page: Page):
    register_ir(client, inline_pipeline("agendavel", QUICK))
    open_ui(page, live_server, "/pipelines/agendavel")
    field = page.get_by_label("Runs simultâneos")
    save = page.get_by_test_id("max-parallel-save")
    expect(field).to_have_value("1")
    expect(save).to_be_disabled()
    field.fill("0")
    expect(page.get_by_test_id("max-parallel-form")).to_contain_text("de 1 a 100")
    expect(save).to_be_disabled()
    field.fill("3")
    save.click()
    expect(page.get_by_test_id("max-parallel-saved")).to_be_visible()
    assert client.get("/pipelines/agendavel").json()["max_parallel_runs"] == 3
    page.reload()
    expect(page.get_by_label("Runs simultâneos")).to_have_value("3")
