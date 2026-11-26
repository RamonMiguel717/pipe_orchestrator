"""S0-13 — erros de uso produzem TagError com pipeline/passo, problema e correção."""

from __future__ import annotations

import pytest

from pipeorc import TagError, pipeline, step
from pipeorc.sdk.build import build


def _build_raises(fn, *fragments):
    with pytest.raises(TagError) as ei:
        build(fn)
    text = str(ei.value)
    for f in fragments:
        assert f in text, text
    return text


def test_if_over_result():
    @step
    def a():
        return True

    @step
    def b(): ...

    @pipeline
    def p():
        if a():
            b()

    _build_raises(p, "resultado de 'a'", "if/while/not", "@branch")


def test_len_over_result():
    @step
    def a():
        return [1]

    @step
    def b(n): ...

    @pipeline
    def p():
        b(len(a()))

    _build_raises(p, "len()")


def test_attribute_and_iteration_and_arith_over_result():
    @step
    def a():
        return {}

    @pipeline
    def p1():
        a().items()

    @pipeline
    def p2():
        for _ in a():
            pass

    @pipeline
    def p3():
        a() + 1

    _build_raises(p1, "atributo '.items'")
    _build_raises(p2, "for/desempacotamento")
    _build_raises(p3, "aritmética")


def test_param_ref_used_as_value():
    @step
    def a(n): ...

    @pipeline
    def p(limite=3):
        a(limite + 1)

    _build_raises(p, "parâmetro 'limite'", "aritmética")


def test_non_serializable_argument():
    @step
    def a(x): ...

    @pipeline
    def p():
        a(object())

    _build_raises(p, "passo 'a'", "'x'", "não é serializável")


def test_empty_pipeline():
    @pipeline
    def p():
        pass

    _build_raises(p, "não chama nenhum passo com tag")


def test_wrong_call_signature():
    @step
    def a(x): ...

    @pipeline
    def p():
        a(1, 2)

    _build_raises(p, "não bate com a assinatura")


def test_wait_for_invalid():
    @step
    def a(): ...

    @pipeline
    def p():
        a(wait_for="outro")

    _build_raises(p, "wait_for=", "recebeu str")


def test_reserved_parameter_name():
    with pytest.raises(TagError) as ei:

        @step
        def a(wait_for): ...

    assert "reservado" in str(ei.value)


def test_pipeline_param_without_default():
    @step
    def a(): ...

    @pipeline
    def p(dia):
        a()

    _build_raises(p, "['dia']", "valor padrão")


def test_pipeline_param_not_serializable():
    @step
    def a(): ...

    @pipeline
    def p(obj=object()):
        a()

    _build_raises(p, "não é serializável")


def test_function_without_pipeline_tag():
    def f(): ...

    with pytest.raises(TagError) as ei:
        build(f)
    assert "não tem @pipeline" in str(ei.value)
