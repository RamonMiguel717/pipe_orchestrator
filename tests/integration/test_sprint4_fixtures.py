"""Pipelines de referência da Sprint 4 (`tests/fixtures/sprint4/`): a mesma pipeline por tags e por blocos
gera a mesma IR (S4-10, equivalência tags ≡ blocos com `wait` e `branch`), e cada uma roda com a semântica
nova de ponta a ponta (S4-08, S4-09, S4-11)."""

from __future__ import annotations

import pathlib
import threading
import time

import pytest

from pipeorc.ir import PipelineIR
from pipeorc.sdk.discovery import discover
from tests.helpers.builder import PipelineBuilder, semantic_view
from tests.integration.conftest import register_ir, run_and_wait, wait_run

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "sprint4"


def _tags(name: str, pipeline: str | None = None) -> PipelineIR:
    found = discover(FIXTURES / f"{name}.py")["pipelines"]
    data = next(p for p in found if p["pipeline"]["name"] == (pipeline or name))
    return PipelineIR.model_validate(data)


def _branch_nome() -> PipelineIR:
    b = PipelineBuilder("branch_nome", description="Valores acima de 3 seguem pelo ramo grande.")
    b.add_block("ler", "extract")
    b.add_block("decidir", "branch", inputs={"n": "ler"})
    b.add_block("grande", "load", inputs={"n": "decidir"})
    b.add_block("pequeno", "load", after=["decidir"])
    b.add_block("depois_pequeno", "notify", inputs={"x": "pequeno"})
    return b.to_ir()


def _branch_booleano() -> PipelineIR:
    b = PipelineBuilder(
        "branch_booleano", description="Com limite 3 ou mais, aprova; abaixo, recusa.", params={"limite": 3}
    )
    b.add_block("ler", "extract", params={"limite": "${param:limite}"})
    b.add_block(
        "conferir",
        "branch",
        inputs={"valor": "ler"},
        branch={"on_true": ["aprovar"], "on_false": ["recusar"]},
    )
    b.add_block("aprovar", "load", after=["conferir"])
    b.add_block("recusar", "load", after=["conferir"])
    return b.to_ir()


def _branch_juncao() -> PipelineIR:
    b = PipelineBuilder(
        "branch_juncao", description="Só um dos ramos roda; a junção recebe None no lugar do outro."
    )
    b.add_block("ler", "extract")
    b.add_block("escolher", "branch", inputs={"linhas": "ler"})
    b.add_block("somar", "transform", inputs={"linhas": "ler"}, after=["escolher"])
    b.add_block("contar", "transform", inputs={"linhas": "ler"}, after=["escolher"])
    b.add_block("juntar", "load", inputs={"soma": "somar", "contagem": "contar"})
    return b.to_ir()


def _wait_arquivo() -> PipelineIR:
    b = PipelineBuilder(
        "wait_arquivo",
        description="Espera o arquivo de entrada e então o processa.",
        params={"caminho": "C:/dados/pronto.txt"},
    )
    b.add_block(
        "arquivo_pronto",
        "wait",
        params={"caminho": "${param:caminho}"},
        wait={"interval_s": 1, "max_wait_s": 30},
    )
    b.add_block("processar", "load", params={"caminho": "${param:caminho}"}, after=["arquivo_pronto"])
    return b.to_ir()


BLOCKS = {
    "branch_nome": _branch_nome,
    "branch_booleano": _branch_booleano,
    "branch_juncao": _branch_juncao,
    "wait_arquivo": _wait_arquivo,
}


@pytest.mark.parametrize("name", sorted(BLOCKS))
def test_tags_and_blocks_give_the_same_ir(name: str):
    assert semantic_view(_tags(name)) == semantic_view(BLOCKS[name]())


def test_options_only_where_configured():
    """Sem opções na tag, a IR não ganha `wait`/`branch` (o hash das pipelines antigas não muda)."""
    plain = _tags("branch_nome").model_dump(mode="json")
    assert all("branch" not in t or t["branch"] is None for t in plain["tasks"])
    configured = {t.id: t for t in _tags("wait_arquivo").tasks}
    assert configured["arquivo_pronto"].wait is not None and configured["processar"].wait is None


def _tasks(run: dict) -> dict:
    return {t["task_id"]: t for t in run["tasks"]}


def _register(client, name: str, pipeline: str | None = None) -> None:
    register_ir(client, _tags(name, pipeline).model_dump(mode="json"))


def test_branch_fixtures_run(client):
    _register(client, "branch_nome")
    tk = _tasks(run_and_wait(client, "branch_nome"))
    assert tk["grande"]["state"] == "SUCCESS"
    assert tk["pequeno"]["branch_skipped"] and tk["depois_pequeno"]["branch_skipped"]

    _register(client, "branch_booleano")
    run = run_and_wait(client, "branch_booleano")
    assert run["state"] == "SUCCESS"
    assert _tasks(run)["aprovar"]["state"] == "SUCCESS" and _tasks(run)["recusar"]["state"] == "SKIPPED"
    low = _tasks(run_and_wait(client, "branch_booleano", {"limite": 1}))
    assert low["aprovar"]["state"] == "SKIPPED" and low["recusar"]["state"] == "SUCCESS"

    _register(client, "branch_juncao")
    run = run_and_wait(client, "branch_juncao")
    tk = _tasks(run)
    assert run["state"] == "SUCCESS" and tk["juntar"]["state"] == "SUCCESS"
    assert tk["somar"]["state"] == "SUCCESS" and tk["contar"]["state"] == "SKIPPED"


def test_wait_fixture_waits_for_the_file(client, tmp_path):
    _register(client, "wait_arquivo")
    target = tmp_path / "pronto.txt"
    r = client.post("/runs", json={"pipeline": "wait_arquivo", "params": {"caminho": target.as_posix()}})
    assert r.status_code == 202, r.text
    writer = threading.Timer(2.5, lambda: target.write_text("chegou\n", encoding="utf-8"))
    writer.start()
    try:
        run = wait_run(client, r.json()["id"], timeout=60)
    finally:
        writer.cancel()
    tk = _tasks(run)
    assert run["state"] == "SUCCESS", run
    waited = tk["arquivo_pronto"]
    assert len(waited["attempts"]) == 1 and waited["attempts"][0]["checks"] >= 2
    assert tk["processar"]["state"] == "SUCCESS"


def test_chained_fixture(client):
    _register(client, "encadeada", "origem")
    _register(client, "encadeada", "destino")
    r = client.post("/pipelines/destino/triggers", json={"kind": "after_pipeline", "upstream": "origem"})
    assert r.status_code == 201, r.text
    upstream = run_and_wait(client, "origem")
    deadline = time.time() + 20
    items: list[dict] = []
    while time.time() < deadline and not items:
        items = client.get("/runs", params={"pipeline": "destino"}).json()["items"]
        time.sleep(0.1)
    assert items and items[0]["parent_run_id"] == upstream["id"] and items[0]["trigger"] == "pipeline"
    assert wait_run(client, items[0]["id"])["state"] == "SUCCESS"
