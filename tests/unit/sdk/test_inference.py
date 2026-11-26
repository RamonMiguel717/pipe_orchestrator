"""S0-12 — regras de inferência do ADR-0003 (os 11 casos de borda do spike A2 v0.3 e mais)."""

from __future__ import annotations

from pipeorc import pipeline, step, test
from pipeorc.sdk.build import build


def _byid(ir):
    return {t.id: t for t in ir.tasks}


def test_data_only_ordering_and_params():
    chamadas = []

    @step
    def gerar(n=1):
        chamadas.append(n)
        return n

    @step
    def somar(a, b):
        return a + b

    @step
    def avisar():
        return "ok"

    @pipeline(name="dados")
    def dados():
        x = gerar(1)
        y = gerar(2)
        s = somar(x, y)
        avisar()
        return s

    byid = _byid(build(dados))
    assert sorted(byid) == ["avisar", "gerar", "gerar_2", "somar"]  # I5
    assert byid["gerar"].params == {"n": 1} and byid["gerar_2"].params == {"n": 2}  # I4
    assert byid["gerar"].after == [] and byid["gerar_2"].after == []  # I1: paralelos
    assert byid["somar"].inputs == {"a": "gerar", "b": "gerar_2"} and byid["somar"].after == []
    assert byid["avisar"].inputs == {} and byid["avisar"].after == []  # solto
    assert chamadas == []  # modo de construção não executa


def test_test_gate_and_wait_for():
    @step
    def a():
        return 1

    @step
    def b():
        return 2

    @test
    def checar(x):
        return x > 0

    @test
    def checar2(y):
        return y > 0

    @step
    def usar(x, y):
        return x + y

    @step
    def fim(): ...

    @pipeline
    def portao():
        x = a()
        y = b()
        checar(x)
        checar2(y)
        r = usar(x, y)
        fim(wait_for=r)

    byid = _byid(build(portao))
    assert byid["a"].after == [] and byid["b"].after == []  # antes do teste não esperam
    assert byid["checar"].inputs == {"x": "a"} and byid["checar"].after == []
    assert byid["checar2"].after == ["checar"]  # portões encadeiam (I2)
    assert byid["usar"].after == ["checar2"]  # redução transitiva (I6)
    assert byid["fim"].after == ["usar"] and byid["fim"].inputs == {}  # wait_for (I3)


def test_wait_for_accepts_list_and_is_reduced():
    @step
    def a(): ...

    @step
    def b(x): ...

    @step
    def c(): ...

    @pipeline
    def p():
        ra = a()
        rb = b(ra)
        c(wait_for=[ra, rb])  # 'a' já é ancestral de 'b'

    assert _byid(build(p))["c"].after == ["b"]


def test_pipeline_params_become_param_refs():
    @step
    def extrair(dia, fonte="x"): ...

    @pipeline
    def p(dia="hoje", limite=10):
        extrair(dia, fonte="api")

    ir = build(p)
    assert ir.pipeline.params == {"dia": "hoje", "limite": 10}
    assert ir.tasks[0].params == {"dia": "${param:dia}", "fonte": "api"}


def test_after_implied_by_inputs_is_dropped_even_with_gate():
    @step
    def a(): ...

    @test
    def t(x): ...

    @step
    def b(y): ...

    @pipeline
    def p():
        x = a()
        tt = t(x)
        b(tt)  # dado vindo do teste: o portão já está implícito

    byid = _byid(build(p))
    assert byid["b"].inputs == {"y": "t"} and byid["b"].after == []


def test_code_reference_is_module_with_callable_name():
    @step(name="renomeado")
    def original(): ...

    @pipeline
    def p():
        original()

    ir = build(p, module_name="m", module_path="/x/m.py")
    t = ir.tasks[0]
    assert t.id == "renomeado" and t.code.kind == "module"
    assert t.code.callable == "original" and t.code.module == "m" and t.code.path == "/x/m.py"
