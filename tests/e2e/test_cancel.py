"""S2-08 — botão "Cancelar" no detalhe do run.

S2-06 / G2 passo 3 — tentativas de retry visíveis na interface.
"""

from __future__ import annotations

import time

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import RUN_TIMEOUT_MS, open_ui, register_ir, run_and_wait, skip_without_ui, wait_run
from tests.integration.conftest import inline_pipeline

skip_without_ui()
pytestmark = pytest.mark.e2e

SLEEPY = [
    (
        "dorme",
        "step",
        "import time\ndef dorme():\n    print('dormindo 30 s...', flush=True)\n"
        "    time.sleep(30)\n    return 1\n",
        {},
    ),
    ("depois", "step", "def depois(x):\n    return x\n", {"inputs": {"x": "dorme"}}),
]

FLAKY_SOURCE = (
    "import os, pathlib\ndef instavel():\n"
    "    marker = pathlib.Path(os.environ['PIPEORC_WORKDIR']).parent / 'n.txt'\n"
    "    n = int(marker.read_text()) if marker.exists() else 0\n"
    "    marker.write_text(str(n + 1))\n"
    "    print(f'tentativa {n + 1}', flush=True)\n"
    "    if n < 2:\n        raise RuntimeError(f'falha {n}')\n"
    "    print('deu certo', flush=True)\n"
    "    return n\n"
)
FLAKY = [("instavel", "step", FLAKY_SOURCE, {"retries": 2})]


def test_cancel_button_cancels_running_run(live_server, client, page: Page):
    register_ir(client, inline_pipeline("dorminhoca", SLEEPY))
    run_id = client.post("/runs", json={"pipeline": "dorminhoca", "trigger": "manual"}).json()["id"]
    open_ui(page, live_server, f"/runs/{run_id}")

    expect(page.get_by_test_id("task-state-dorme")).to_have_text("Executando", timeout=20_000)
    expect(page.get_by_test_id("log-body")).to_contain_text("dormindo 30 s", timeout=20_000)
    button = page.get_by_test_id("cancel-run")
    expect(button).to_be_enabled()
    expect(button).to_have_accessible_name("Cancelar")

    # "Voltar" fecha o diálogo sem cancelar
    button.click()
    dialog = page.get_by_test_id("cancel-run-dialog")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("Cancelar este run?")
    expect(dialog).to_contain_text("interrompidos")
    dialog.get_by_role("button", name="Voltar").click()
    expect(dialog).to_have_count(0)
    assert client.get(f"/runs/{run_id}").json()["state"] == "RUNNING"

    # confirmar cancela: a tentativa é interrompida e o detalhe (ao vivo) chega a "Cancelado"
    t0 = time.time()
    button.click()
    page.get_by_test_id("cancel-run-dialog").get_by_role("button", name="Sim, cancelar o run").click()
    expect(page.get_by_test_id("run-state")).to_have_text("Cancelado", timeout=20_000)
    assert time.time() - t0 < 20, "o cancelamento deveria interromper a espera de 30 s"
    expect(page.get_by_test_id("cancel-run")).to_have_count(0)  # some no estado final
    expect(page.get_by_test_id("run-live")).to_have_count(0)
    expect(page.get_by_test_id("run-error")).to_contain_text("cancelado a pedido")
    expect(page.get_by_test_id("task-state-dorme")).to_have_text("Cancelado")
    expect(page.get_by_test_id("task-state-depois")).to_have_text("Cancelado")
    expect(page.get_by_test_id("task-attempt-depois")).to_have_text("não iniciada")
    expect(page.get_by_test_id("run-state")).to_have_attribute("data-state", "CANCELLED")

    run = client.get(f"/runs/{run_id}").json()
    assert run["state"] == "CANCELLED" and run["error"] == "cancelado a pedido"


def test_cancel_button_on_queued_run(live_server, client, page: Page):
    # limite padrão de 1 run por pipeline: o segundo fica na fila (PENDING)
    register_ir(client, inline_pipeline("dorminhoca", SLEEPY))
    first = client.post("/runs", json={"pipeline": "dorminhoca"}).json()["id"]
    second = client.post("/runs", json={"pipeline": "dorminhoca"}).json()["id"]
    open_ui(page, live_server, f"/runs/{second}")
    expect(page.get_by_test_id("run-state")).to_have_text("Pendente")
    page.get_by_test_id("cancel-run").click()
    dialog = page.get_by_test_id("cancel-run-dialog")
    expect(dialog).to_contain_text("na fila")
    dialog.get_by_role("button", name="Sim, cancelar o run").click()
    expect(page.get_by_test_id("run-state")).to_have_text("Cancelado", timeout=15_000)
    expect(page.get_by_test_id("cancel-run")).to_have_count(0)
    # nunca começou: sem duração de execução (antes mostrava o tempo na fila)
    open_ui(page, live_server, "/runs")
    expect(page.get_by_test_id(f"run-row-{second}").locator("td").last).to_have_text("—")
    # o primeiro segue rodando; encerra pela API para não segurar o teste
    assert client.get(f"/runs/{first}").json()["state"] in ("PENDING", "RUNNING")
    client.post(f"/runs/{first}:cancel")
    assert wait_run(client, first, timeout=20)["state"] == "CANCELLED"


def test_retry_attempts_are_visible_with_logs_per_attempt(live_server, client, page: Page):
    register_ir(client, inline_pipeline("instavel", FLAKY))
    run = run_and_wait(client, "instavel")
    assert run["state"] == "SUCCESS"
    open_ui(page, live_server, f"/runs/{run['id']}")

    expect(page.get_by_test_id("task-state-instavel")).to_have_text("Sucesso")
    expect(page.get_by_test_id("task-attempt-instavel")).to_have_text("3/3")
    expect(page.get_by_test_id("task-duration-instavel")).not_to_have_text("—")

    chips = page.get_by_test_id("attempt-chips")
    expect(chips.get_by_role("button")).to_have_count(3)
    expect(page.get_by_test_id("attempt-chip-1")).to_contain_text("1 · Falhou")
    expect(page.get_by_test_id("attempt-chip-2")).to_contain_text("2 · Falhou")
    expect(page.get_by_test_id("attempt-chip-3")).to_contain_text("3 · Sucesso")
    # cada chip mostra a duração da tentativa (ms ou s)
    for n in (1, 2, 3):
        expect(page.get_by_test_id(f"attempt-chip-{n}").locator(".attempt-chip-duration")).to_contain_text(
            "s"
        )

    # padrão: a tentativa mais recente
    expect(page.get_by_test_id("attempt-chip-3")).to_have_attribute("aria-pressed", "true")
    body = page.get_by_test_id("log-body")
    expect(body).to_contain_text("deu certo")

    # tentativa 1: o log tem a falha
    page.get_by_test_id("attempt-chip-1").click()
    expect(page.get_by_test_id("attempt-chip-1")).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_test_id("attempt-chip-3")).to_have_attribute("aria-pressed", "false")
    expect(body).to_contain_text("tentativa 1")
    expect(body).to_contain_text("RuntimeError: falha 0")
    expect(page.get_by_test_id("log-finished")).to_contain_text("Falhou")

    page.get_by_test_id("attempt-chip-2").click()
    expect(body).to_contain_text("RuntimeError: falha 1")
    page.get_by_test_id("attempt-chip-3").click()
    expect(body).to_contain_text("deu certo")
    expect(body).not_to_contain_text("RuntimeError")


def test_retry_wait_is_shown_live(server_factory, page: Page):
    # espera entre tentativas longa o bastante para ser vista na interface
    server = server_factory(retry_backoff_base_s=2.5, retry_backoff_max_s=2.5)
    page.set_default_timeout(15_000)
    with server.client() as client:
        register_ir(client, inline_pipeline("instavel", FLAKY))
        run_id = client.post("/runs", json={"pipeline": "instavel", "trigger": "manual"}).json()["id"]
        open_ui(page, server, f"/runs/{run_id}")

        expect(page.get_by_test_id("task-state-instavel")).to_have_text(
            "Aguardando nova tentativa", timeout=20_000
        )
        expect(page.get_by_test_id("log-retry-wait")).to_contain_text("aguardando nova tentativa")
        expect(page.get_by_test_id("run-state")).to_have_text("Executando")
        # termina sozinho e as três tentativas ficam visíveis
        expect(page.get_by_test_id("run-state")).to_have_text("Sucesso", timeout=RUN_TIMEOUT_MS)
        expect(page.get_by_test_id("attempt-chips").get_by_role("button")).to_have_count(3)
        expect(page.get_by_test_id("attempt-chip-3")).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_test_id("log-body")).to_contain_text("deu certo")
