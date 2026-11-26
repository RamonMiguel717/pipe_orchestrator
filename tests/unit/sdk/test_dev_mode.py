"""S0-14 — modo de desenvolvimento: chamar a pipeline fora do registro executa tudo em processo."""

from __future__ import annotations

import subprocess

from pipeorc import pipeline, step, test


def test_direct_call_executes_steps_and_ignores_wait_for():
    chamadas = []

    @step
    def a():
        chamadas.append("a")
        return 1

    @test
    def t(x):
        chamadas.append("t")
        assert x == 1

    @step
    def b(x, extra=0):
        chamadas.append("b")
        return x + extra

    @pipeline
    def p(extra=10):
        x = a()
        t(x)
        r = b(x, extra=extra)
        b(x, wait_for=r)  # ignorado em modo dev
        return r

    assert p() == 11
    assert chamadas == ["a", "t", "b", "b"]


def test_example_runs_as_script(exemplo_etl, python):
    r = subprocess.run([python, str(exemplo_etl)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert "buscando vendas" in r.stdout and "pipeline concluída" in r.stdout
