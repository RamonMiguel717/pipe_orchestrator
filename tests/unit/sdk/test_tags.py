"""S0-11 — tags importáveis, uso com e sem parênteses, kwargs aceitos e rejeitados."""

from __future__ import annotations

import pytest

import pipeorc
from pipeorc import TagError, container, extract, load, notify, pipeline, step, test, transform
from pipeorc.sdk.build import build


def test_all_tags_exported():
    for name in (
        "pipeline",
        "step",
        "test",
        "extract",
        "transform",
        "load",
        "notify",
        "branch",
        "wait",
        "container",
    ):
        assert callable(getattr(pipeorc, name))


def test_bare_and_called_forms_are_equivalent():
    @step
    def a():
        return 1

    @step()
    def b():
        return 2

    @step(retries=2, timeout=30, docker="python:3.12-slim", name="c_renomeado", params={"k": 1})
    def c():
        return 3

    assert a.__pipeorc_tag__ == b.__pipeorc_tag__ == c.__pipeorc_tag__ == "step"
    assert c.__pipeorc_options__["retries"] == 2 and c.__pipeorc_options__["name"] == "c_renomeado"
    assert a() == 1 and b() == 2 and c() == 3  # fora do registro, executam


def test_typed_tags_set_type():
    tags = {extract: "extract", transform: "transform", load: "load", notify: "notify", test: "test"}
    for tag, expected in tags.items():

        @tag
        def f(): ...

        assert f.__pipeorc_tag__ == expected


def test_unknown_option_lists_accepted():
    with pytest.raises(TagError) as ei:
        step(retry=2)
    assert "retry" in str(ei.value) and "retries" in str(ei.value)


@pytest.mark.parametrize(
    "kwargs, fragment",
    [
        ({"retries": -1}, "retries"),
        ({"retries": "2"}, "retries"),
        ({"timeout": 0}, "timeout"),
        ({"name": "1abc"}, "name="),
        ({"params": {"x": object()}}, "params="),
        ({"docker": ""}, "docker="),
        ({"docker": "img", "executor": "local"}, "não os dois"),
        ({"executor": {"kind": "docker"}}, "sem 'image'"),
        ({"executor": "k8s"}, "executor inválido"),
    ],
)
def test_option_validation(kwargs, fragment):
    with pytest.raises(TagError) as ei:
        step(**kwargs)(lambda: None)
    assert fragment in str(ei.value)


def test_container_tag_requires_image_and_command():
    with pytest.raises(TagError):
        container(image="alpine")(lambda: None)

    @container(image="alpine", command="echo oi", env={"A": "1"})
    def limpar(): ...

    @pipeline
    def p():
        limpar()

    ir = build(p)
    t = ir.tasks[0]
    assert t.type == "container" and t.code is None
    assert t.executor.kind == "docker" and t.executor.image == "alpine" and t.executor.env == {"A": "1"}
    assert t.params == {"command": "echo oi"}


def test_pipeline_tag_metadata():
    @pipeline(name="minha-pipe", schedule="0 * * * *", description="desc")
    def f(): ...

    assert f.__pipeorc_pipeline__ == {"name": "minha-pipe", "schedule": "0 * * * *", "description": "desc"}

    @pipeline
    def g():
        """Docstring vira descrição."""

    assert (
        g.__pipeorc_pipeline__["name"] == "g"
        and g.__pipeorc_pipeline__["description"] == "Docstring vira descrição."
    )

    with pytest.raises(TagError):
        pipeline(name="com espaço")(lambda: None)
