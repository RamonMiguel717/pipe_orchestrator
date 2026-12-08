"""S4-08 — `branch`: o retorno escolhe os dependentes que seguem; os outros ficam SKIPPED (DoR-4, DoR-5)."""

from __future__ import annotations

import json

from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait


def _tasks(run: dict) -> dict:
    return {t["task_id"]: t for t in run["tasks"]}


def _step(name: str, body: str = "return '{name}'", args: str = "") -> str:
    return f"def {name}({args}):\n    {body.format(name=name)}\n"


def _branch_pipeline(name: str, decision: str, branch: dict | None = None, extra: list | None = None) -> dict:
    steps = [
        ("ler", "extract", _step("ler", "return 5"), {}),
        ("decidir", "branch", f"def decidir(n):\n    return {decision}\n", {"inputs": {"n": "ler"}}),
        ("grande", "load", _step("grande", args="n"), {"inputs": {"n": "decidir"}}),
        ("pequeno", "load", _step("pequeno"), {"after": ["decidir"]}),
        ("depois_pequeno", "notify", _step("depois_pequeno", args="x"), {"inputs": {"x": "pequeno"}}),
    ]
    if branch is not None:
        steps[1][3]["branch"] = branch
    return inline_pipeline(name, steps + (extra or []))


def test_name_chooses_branch_and_skips_the_other_with_descendants(client):
    register_ir(client, _branch_pipeline("ramo_nome", "'grande' if n > 3 else 'pequeno'"))
    run = run_and_wait(client, "ramo_nome")
    tk = _tasks(run)
    assert run["state"] == "SUCCESS", run
    assert tk["grande"]["state"] == "SUCCESS"
    for skipped in ("pequeno", "depois_pequeno"):
        assert tk[skipped]["state"] == "SKIPPED"
        assert tk[skipped]["branch_skipped"] is True
        assert tk[skipped]["error"] == "ramo não escolhido por 'decidir'"
    assert tk["grande"]["branch_skipped"] is False


def test_boolean_uses_on_true_and_on_false(client):
    branch = {"on_true": ["grande"], "on_false": ["pequeno"]}
    register_ir(client, _branch_pipeline("ramo_bool", "n < 3", branch))
    tk = _tasks(run_and_wait(client, "ramo_bool"))
    assert tk["grande"]["state"] == "SKIPPED" and tk["grande"]["branch_skipped"]
    assert tk["pequeno"]["state"] == "SUCCESS"
    assert tk["depois_pequeno"]["state"] == "SUCCESS"


def test_list_and_none(client):
    register_ir(client, _branch_pipeline("ramo_lista", "['grande', 'pequeno']"))
    run = run_and_wait(client, "ramo_lista")
    assert run["state"] == "SUCCESS"
    assert all(t["state"] == "SUCCESS" for t in run["tasks"])

    register_ir(client, _branch_pipeline("ramo_nenhum", "None"))
    run = run_and_wait(client, "ramo_nenhum")
    tk = _tasks(run)
    assert run["state"] == "SUCCESS", run
    assert {k for k, v in tk.items() if v["state"] == "SKIPPED"} == {"grande", "pequeno", "depois_pequeno"}


def test_join_runs_with_none_from_skipped_branch(client, live_server):
    join = [
        (
            "juntar",
            "step",
            "def juntar(a, b):\n    return {'a': a, 'b': b}\n",
            {"inputs": {"a": "grande", "b": "depois_pequeno"}},
        )
    ]
    register_ir(client, _branch_pipeline("ramo_juncao", "'grande'", extra=join))
    run = run_and_wait(client, "ramo_juncao")
    tk = _tasks(run)
    assert run["state"] == "SUCCESS", run
    assert tk["juntar"]["state"] == "SUCCESS"
    out = live_server.settings.runs_dir / run["id"] / "juntar" / "attempt-1" / "outputs.json"
    assert json.loads(out.read_text(encoding="utf-8")) == {"a": "grande", "b": None}


def test_failure_in_chosen_branch_skips_join_and_fails_run(client):
    join = [("juntar", "step", _step("juntar", args="a, b"), {"inputs": {"a": "grande", "b": "pequeno"}})]
    ir = _branch_pipeline("ramo_falha", "'grande'", extra=join)
    for tk in ir["tasks"]:
        if tk["id"] == "grande":
            tk["code"]["source"] = "def grande(n):\n    raise RuntimeError('quebrou')\n"
    register_ir(client, ir)
    run = run_and_wait(client, "ramo_falha")
    tk = _tasks(run)
    assert run["state"] == "FAILED"
    assert tk["pequeno"]["branch_skipped"] is True
    assert tk["juntar"]["state"] == "SKIPPED" and tk["juntar"]["branch_skipped"] is False
    assert "grande" in tk["juntar"]["error"]


def test_unknown_name_fails_the_branch(client):
    register_ir(client, _branch_pipeline("ramo_errado", "'carregar'"))
    run = run_and_wait(client, "ramo_errado")
    tk = _tasks(run)
    assert run["state"] == "FAILED"
    assert tk["decidir"]["state"] == "FAILED"
    err = tk["decidir"]["attempts"][-1]["error"]
    assert err == "o ramo 'carregar' não depende de 'decidir'. Dependentes diretos: grande, pequeno"
    assert tk["grande"]["state"] == "SKIPPED" and not tk["grande"]["branch_skipped"]


def test_boolean_without_config_and_bad_value_fail_with_message(client):
    register_ir(client, _branch_pipeline("ramo_sem_config", "True"))
    tk = _tasks(run_and_wait(client, "ramo_sem_config"))
    assert "on_true/on_false" in tk["decidir"]["attempts"][-1]["error"]

    register_ir(client, _branch_pipeline("ramo_valor", "{'x': 1}"))
    tk = _tasks(run_and_wait(client, "ramo_valor"))
    err = tk["decidir"]["attempts"][-1]["error"]
    assert err.startswith("o branch precisa devolver o nome de um passo") and json.dumps({"x": 1}) in err


def test_register_refuses_on_true_that_is_not_a_dependent(client):
    ir = _branch_pipeline("ramo_config_errada", "True", {"on_true": ["grande"], "on_false": []})
    next(t for t in ir["tasks"] if t["id"] == "decidir")["branch"]["on_true"] = ["ler"]
    r = client.post("/pipelines:register", json=ir)
    assert r.status_code == 422
    assert "o ramo 'ler' não depende de 'decidir'" in r.text
