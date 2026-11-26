"""S0-07 — IR inválida é rejeitada com mensagem que cita o campo."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from pipeorc.ir import PipelineIR
from pipeorc.ir.errors import validation_details


def _ir(tasks, **meta):
    return {
        "ir_version": "0.1",
        "pipeline": {"name": "p", "source": {"kind": "builder"}, **meta},
        "tasks": tasks,
    }


def _task(tid, **kw):
    base = {
        "id": tid,
        "type": "step",
        "code": {"kind": "inline", "source": "def f(): pass", "entrypoint": "f"},
    }
    base.update(kw)
    return base


def _messages(exc: ValidationError) -> str:
    return " | ".join(f"{d['field']}: {d['message']}" for d in validation_details(exc))


def test_valid_minimal():
    PipelineIR.model_validate(_ir([_task("a")]))


@pytest.mark.parametrize(
    "tasks, expected",
    [
        ([_task("a", type="extrair")], "type"),
        ([_task("a", executor={"kind": "docker"})], "image"),
        ([_task("a", after=["nao_existe"])], "depende de 'nao_existe', que não existe"),
        ([_task("a", after=["b"]), _task("b", after=["a"])], "ciclo de dependências"),
        ([_task("a"), _task("a")], "ids de tarefa duplicados"),
        ([_task("a", after=["a"])], "depende dela mesma"),
        ([_task("a", inputs={"x": "zz"})], "depende de 'zz'"),
        ([_task("a", code=None)], "falta 'code'"),
        ([_task("1a")], "formato inválido"),
        ([_task("a", retries=-1)], "retries"),
        ([_task("a", campo_extra=1)], "campo não reconhecido"),
        ([{"id": "c", "type": "container", "executor": {"kind": "local"}}], "exige executor docker"),
        (
            [
                {
                    "id": "c",
                    "type": "container",
                    "executor": {"kind": "docker", "image": "alpine"},
                    "params": {},
                }
            ],
            "exige params.command",
        ),
    ],
)
def test_invalid_irs(tasks, expected):
    with pytest.raises(ValidationError) as ei:
        PipelineIR.model_validate(_ir(tasks))
    assert expected in _messages(ei.value), _messages(ei.value)


def test_empty_tasks_rejected():
    with pytest.raises(ValidationError) as ei:
        PipelineIR.model_validate(_ir([]))
    assert "tasks" in _messages(ei.value)


def test_pipeline_name_pattern():
    with pytest.raises(ValidationError):
        PipelineIR.model_validate(_ir([_task("a")], name="nome com espaço"))


def test_graph_helpers():
    ir = PipelineIR.model_validate(
        _ir([_task("a"), _task("b", inputs={"x": "a"}), _task("c", after=["b"]), _task("d")])
    )
    assert ir.dependencies("c") == {"b"}
    assert ir.dependents("a") == {"b"}
    assert ir.topological_order() == ["a", "d", "b", "c"]
