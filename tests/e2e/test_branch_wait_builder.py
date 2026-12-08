"""S4-10 — no construtor, `branch` e `wait` ganham propriedades próprias (Intervalo/Espera máxima e Se
verdadeiro/Se falso) que vão para a IR; no run, o ramo pulado aparece esmaecido e o `wait` mostra a
próxima verificação (S4-08, S4-09). D-25: campo desligado não parece ativo na visão somente leitura."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.builder_helpers import add_block, open_builder, save, select_block, set_code, wait_server_ok
from tests.e2e.conftest import open_ui, register_example, skip_without_ui
from tests.integration.conftest import inline_pipeline, register_ir

skip_without_ui()
pytestmark = pytest.mark.e2e

DECIDE = "def ramificar():\n    return False\n"
YES = 'def sim():\n    return "sim"\n'
NO = 'def nao():\n    return "nao"\n'
WAIT = "def esperar():\n    return True\n"


def _after(page: Page, block: str, source: str) -> None:
    select_block(page, block)
    page.get_by_test_id("prop-after-add").select_option(source)
    expect(page.get_by_test_id(f"after-{source}")).to_be_visible()


def test_branch_and_wait_properties_reach_the_ir_and_the_run(live_server, client, page: Page):
    open_builder(page, live_server)
    page.get_by_test_id("meta-name").fill("ramos")
    add_block(page, "branch")
    set_code(page, DECIDE)
    for name, code in (("sim", YES), ("nao", NO)):
        added = add_block(page, "step")
        set_code(page, code.replace(name, added, 1))
        select_block(page, added)
        page.get_by_test_id("prop-name").fill(name)
        page.get_by_test_id("prop-name").press("Enter")
        expect(page.get_by_test_id(f"block-node-{name}")).to_be_visible()
        _after(page, name, "ramificar")
    add_block(page, "wait")
    set_code(page, WAIT)

    # wait: campos com os padrões como dica; preencher vai para a IR
    wait_props = page.get_by_test_id("prop-wait")
    expect(page.get_by_test_id("prop-wait-interval")).to_have_attribute("placeholder", "60")
    expect(page.get_by_test_id("prop-wait-max")).to_have_attribute("placeholder", "3600")
    expect(wait_props).to_contain_text("Intervalo (s)")
    expect(wait_props).to_contain_text("Espera máxima (s)")
    page.get_by_test_id("prop-wait-interval").fill("2")
    page.get_by_test_id("prop-wait-max").fill("1")
    expect(page.get_by_test_id("builder-problems")).to_contain_text(
        "a espera máxima não pode ser menor que o intervalo"
    )
    page.get_by_test_id("prop-wait-max").fill("30")

    # branch: só os blocos ligados depois dele aparecem como ramos
    select_block(page, "ramificar")
    branch_props = page.get_by_test_id("prop-branch")
    expect(branch_props).to_contain_text("Se verdadeiro")
    expect(branch_props).to_contain_text("Se falso")
    expect(branch_props.locator("tbody tr")).to_have_count(2)
    page.get_by_test_id("prop-branch-true-sim").check()
    page.get_by_test_id("prop-branch-false-nao").check()
    page.get_by_test_id("prop-branch-true-nao").check()  # trocar de lado tira do outro
    expect(page.get_by_test_id("prop-branch-false-nao")).not_to_be_checked()
    page.get_by_test_id("prop-branch-false-nao").check()
    expect(page.get_by_test_id("palette")).not_to_contain_text("Sprint 4")

    wait_server_ok(page)
    assert save(page) == "Versão 1 salva."
    tasks = {t["id"]: t for t in client.get("/pipelines/ramos/versions/1").json()["tasks"]}
    assert tasks["ramificar"]["branch"] == {"on_true": ["sim"], "on_false": ["nao"]}
    assert tasks["esperar"]["wait"] == {"interval_s": 2, "max_wait_s": 30}
    assert "branch" not in tasks["sim"] and "wait" not in tasks["sim"]

    page.get_by_test_id("builder-run").click()
    expect(page.get_by_test_id("builder-run-state")).to_have_text("Sucesso", timeout=60_000)
    skipped = page.get_by_test_id("block-node-sim")
    expect(skipped).to_have_attribute("data-branch-skipped", "true")
    expect(skipped).to_have_css("opacity", "0.5")
    expect(page.get_by_test_id("block-node-nao")).to_have_attribute("data-run-state", "SUCCESS")

    run_id = client.get("/runs", params={"pipeline": "ramos"}).json()["items"][0]["id"]
    open_ui(page, live_server, f"/runs/{run_id}")
    row = page.get_by_test_id("task-row-sim")
    expect(row).to_have_attribute("data-branch-skipped", "true")
    expect(row).to_have_attribute("title", re.compile("o passo de ramificação escolheu o outro caminho"))
    expect(row.locator("td").first).to_have_css("opacity", "0.55")
    # ramo não escolhido não é erro: o motivo fica em cinza (achado da demonstração G4)
    expect(row.locator(".error-text")).to_have_css("color", "rgb(100, 116, 139)")


def test_waiting_task_shows_next_check(live_server, client, page: Page, tmp_path):
    marker = (tmp_path / "pronto.txt").as_posix()
    code = f"def esperar():\n    import os\n    return os.path.exists({marker!r})\n"
    long_value = (
        "C:/Users/alguem/AppData/Local/Temp/uma/pasta/bem/comprida/" + "x" * 80 + "/vendas_do_dia.csv"
    )
    register_ir(
        client,
        inline_pipeline(
            "espera",
            [("esperar", "wait", code, {"wait": {"interval_s": 3, "max_wait_s": 60}})],
            params={"origem": "padrão"},
        ),
    )
    run = client.post("/runs", json={"pipeline": "espera", "params": {"origem": long_value}}).json()
    page.set_default_timeout(15_000)
    open_ui(page, live_server, f"/runs/{run['id']}")
    expect(page.get_by_test_id("task-state-esperar")).to_have_text("Aguardando condição")
    expect(page.get_by_test_id("task-next-esperar")).to_contain_text(
        re.compile(r"próxima verificação (em \d+ s|agora)")
    )
    # parâmetro longo quebra dentro do quadro, sem alargar a página (achado da demonstração G4)
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    name = page.locator(".card-params td:first-child code").first
    assert name.evaluate("e => e.getClientRects().length") == 1, "o nome do parâmetro não quebra"
    log = page.locator(".log-line .log-text")
    expect(log.nth(1)).to_be_visible(timeout=15_000)  # a 2ª verificação chegou ao vivo
    (tmp_path / "pronto.txt").write_text("ok", encoding="utf-8")
    expect(page.get_by_test_id("run-state")).to_have_text("Sucesso", timeout=30_000)
    expect(page.get_by_test_id("task-attempt-esperar")).to_contain_text("verificação(ões)")
    # linhas que chegaram ao vivo têm a hora no começo, como as do arquivo (achado da demonstração G4)
    stamp = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3} ")
    texts = log.all_inner_texts()
    assert len(texts) >= 2 and all(stamp.match(t) for t in texts), texts


def test_disabled_fields_look_disabled_in_read_only_view(live_server, client, page: Page, exemplo_etl):
    """D-25: na visão somente leitura, caixas de escolha e campos desligados têm cor e cursor de desligado."""
    register_example(client, exemplo_etl)
    open_builder(page, live_server, "/builder/etl_vendas")
    select_block(page, "validar")
    source = page.get_by_test_id("prop-source-vendas")
    expect(source).to_be_disabled()
    expect(source).to_have_css("cursor", "not-allowed")
    expect(source).to_have_css("background-color", "rgb(241, 245, 249)")
    expect(source).to_have_css("color", "rgb(100, 116, 139)")
    retries = page.get_by_test_id("prop-retries")
    expect(retries).to_be_disabled()
    expect(retries).to_have_css("cursor", "not-allowed")
    local = page.get_by_test_id("prop-executor-local")
    expect(local).to_be_disabled()
    expect(local).to_have_css("opacity", "0.5")


def test_builder_route_opens_a_pipeline_named_new(live_server, client, page: Page):
    """D-24: a pipeline nova abre em /builder; uma pipeline chamada "new" abre normalmente."""
    register_ir(client, inline_pipeline("new", [("a", "step", "def a():\n    return 1\n", {})]))
    open_builder(page, live_server, "/builder/new")
    expect(page.get_by_test_id("block-node-a")).to_be_visible()
    open_builder(page, live_server, "/builder")
    expect(page.locator("[data-testid^='block-node-']")).to_have_count(0)
