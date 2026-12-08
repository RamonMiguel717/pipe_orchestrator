"""Emenda 2 do ADR-0005 e Emenda 1 do ADR-0004: `wait`/`branch` opcionais na IR v0.1, tipos e executores
de plugin com prefixo. Uma pipeline sem as opções novas mantém o hash de antes (regressão)."""

from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from pipeorc.ir import BranchConfig, PipelineIR, WaitConfig, canonical_dict, ir_hash

# IR de referência com branch e wait SEM as opções novas: o hash foi medido antes da Sprint 4
REFERENCE_HASH = "e36eecdb4b7a59417252ec542089c990c8ee303480e9375bb3b67c0904335afc"
REFERENCE = {
    "ir_version": "0.1",
    "pipeline": {
        "name": "ref_hash",
        "description": "",
        "version": None,
        "schedule": {"cron": "0 6 * * *"},
        "params": {"dia": "hoje"},
        "source": {"kind": "tags", "module": "ref", "path": "C:/x/ref.py"},
    },
    "tasks": [
        {
            "id": "ler",
            "type": "extract",
            "inputs": {},
            "after": [],
            "retries": 1,
            "timeout_s": 30,
            "params": {"dia": "${param:dia}"},
            "executor": {"kind": "local"},
            "code": {
                "kind": "module",
                "language": "python",
                "module": "ref",
                "callable": "ler",
                "path": "C:/x/ref.py",
            },
        },
        {
            "id": "decidir",
            "type": "branch",
            "inputs": {"d": "ler"},
            "after": [],
            "retries": 0,
            "timeout_s": None,
            "params": {},
            "executor": {"kind": "docker", "image": "python:3.12-slim", "env": {}},
            "code": {
                "kind": "inline",
                "language": "python",
                "source": "def decidir(d):\n    return 'x'\n",
                "entrypoint": "decidir",
            },
        },
        {
            "id": "esperar",
            "type": "wait",
            "inputs": {},
            "after": ["decidir"],
            "retries": 0,
            "timeout_s": None,
            "params": {},
            "executor": {"kind": "local"},
            "code": {
                "kind": "module",
                "language": "python",
                "module": "ref",
                "callable": "esperar",
                "path": "C:/x/ref.py",
            },
        },
    ],
}


def _ir(mutate=None) -> dict:
    data = copy.deepcopy(REFERENCE)
    if mutate:
        mutate(data)
    return data


def _task(data: dict, task_id: str) -> dict:
    return next(t for t in data["tasks"] if t["id"] == task_id)


def test_hash_unchanged_without_new_options():
    ir = PipelineIR.model_validate(REFERENCE)
    assert ir_hash(ir) == REFERENCE_HASH
    assert all("wait" not in t and "branch" not in t for t in canonical_dict(ir)["tasks"])


def test_new_options_enter_the_canonical_form_and_change_the_hash():
    def add(data):
        _task(data, "esperar")["wait"] = {"interval_s": 5, "max_wait_s": 60}

    ir = PipelineIR.model_validate(_ir(add))
    assert _task(canonical_dict(ir), "esperar")["wait"] == {"interval_s": 5, "max_wait_s": 60}
    assert ir_hash(ir) != REFERENCE_HASH


def test_wait_defaults_and_limits():
    assert WaitConfig.model_validate({}).model_dump() == {"interval_s": 60, "max_wait_s": 3600}
    with pytest.raises(ValidationError, match="max_wait_s"):
        WaitConfig.model_validate({"interval_s": 60, "max_wait_s": 10})
    with pytest.raises(ValidationError):
        WaitConfig.model_validate({"interval_s": 0, "max_wait_s": 10})


def test_wait_and_branch_only_on_their_own_types():
    def wrong(data):
        _task(data, "ler")["wait"] = {"interval_s": 5, "max_wait_s": 60}

    with pytest.raises(ValidationError, match="wait"):
        PipelineIR.model_validate(_ir(wrong))

    def wrong_branch(data):
        _task(data, "esperar")["branch"] = {"on_true": [], "on_false": []}

    with pytest.raises(ValidationError, match="branch"):
        PipelineIR.model_validate(_ir(wrong_branch))


def test_branch_targets_must_be_direct_dependents():
    def ok(data):
        _task(data, "decidir")["branch"] = {"on_true": ["esperar"], "on_false": []}

    ir = PipelineIR.model_validate(_ir(ok))
    assert ir.tasks[1].branch == BranchConfig(on_true=["esperar"], on_false=[])

    def bad(data):
        _task(data, "decidir")["branch"] = {"on_true": ["ler"], "on_false": []}

    with pytest.raises(ValidationError, match="o ramo 'ler' não depende de 'decidir'"):
        PipelineIR.model_validate(_ir(bad))


@pytest.mark.parametrize("name", ["exemplo.sql", "meu_plugin.consulta_2"])
def test_plugin_type_and_executor_names(name: str):
    def plugin(data):
        task = _task(data, "ler")
        task["type"] = name
        task["executor"] = {"kind": name, "config": {"fila": "a"}}

    ir = PipelineIR.model_validate(_ir(plugin))
    task = ir.tasks[0]
    assert task.is_plugin_type and task.executor.kind == name


@pytest.mark.parametrize("name", ["sql", "Exemplo.sql", "exemplo.", ".sql", "a.b.c", "exemplo-x.sql"])
def test_bad_plugin_names_are_refused(name: str):
    def plugin(data):
        _task(data, "ler")["type"] = name

    with pytest.raises(ValidationError):
        PipelineIR.model_validate(_ir(plugin))
