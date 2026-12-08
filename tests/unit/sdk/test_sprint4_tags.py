"""SDK da Sprint 4: opções de `@wait`/`@branch` (S4-08, S4-09, S4-10) e tags de plugin pelo espaço de nomes
`pipeorc.tags` (DoR-8)."""

from __future__ import annotations

import pytest

import pipeorc.tags
from pipeorc import TagError, branch, pipeline, step, wait
from pipeorc.ir import canonical_dict
from pipeorc.sdk.build import build
from pipeorc.sdk.tags import type_config


def test_type_config_only_with_options():
    assert type_config("wait", {}) == {}
    assert type_config("wait", {"interval": 5}) == {"wait": {"interval_s": 5, "max_wait_s": 3600}}
    assert type_config("wait", {"max_wait": 90}) == {"wait": {"interval_s": 60, "max_wait_s": 90}}
    assert type_config("branch", {"on_true": "a"}) == {"branch": {"on_true": ["a"], "on_false": []}}
    assert type_config("step", {"interval": 5}) == {}


@pytest.mark.parametrize(
    "kwargs, fragment",
    [
        ({"interval": 0}, "interval= deve ser um inteiro de segundos >= 1"),
        ({"interval": "5"}, "interval= deve ser um inteiro"),
        ({"max_wait": 1.5}, "max_wait= deve ser um inteiro"),
        ({"interval": 60, "max_wait": 10}, "max_wait= precisa ser maior ou igual a interval="),
    ],
)
def test_wait_option_validation(kwargs, fragment):
    with pytest.raises(TagError, match=fragment):

        @wait(**kwargs)
        def esperar():
            return True


@pytest.mark.parametrize("value", [3, ["ok", 2], "não-é-nome"])
def test_branch_option_validation(value):
    with pytest.raises(TagError, match="espera o nome de um passo ou uma lista de nomes"):

        @branch(on_true=value)
        def decidir():
            return True


def test_options_reach_the_ir():
    @step
    def ler():
        return 1

    @branch(on_true="sim", on_false=["nao"])
    def decidir(x):
        return x > 0

    @step
    def sim():
        return "s"

    @step
    def nao():
        return "n"

    @wait(interval=2)
    def pronto():
        return True

    @pipeline
    def p():
        d = decidir(ler())
        sim(wait_for=d)
        nao(wait_for=d)
        pronto()

    tasks = {t["id"]: t for t in canonical_dict(build(p))["tasks"]}
    assert tasks["decidir"]["branch"] == {"on_true": ["sim"], "on_false": ["nao"]}
    assert tasks["pronto"]["wait"] == {"interval_s": 2, "max_wait_s": 3600}
    assert "wait" not in tasks["sim"] and "branch" not in tasks["ler"]


def test_plugin_tags_namespace(monkeypatch):
    monkeypatch.setattr(pipeorc.tags, "plugin_type_names", lambda: ["exemplo.sql", "exemplo.csv", "outro.x"])
    exemplo = pipeorc.tags.exemplo
    assert "sql" in repr(exemplo) and "csv" in repr(exemplo)

    @exemplo.sql
    def consulta():
        return "select 1"

    @pipeline
    def p():
        consulta()

    (task,) = canonical_dict(build(p))["tasks"]
    assert task["type"] == "exemplo.sql"
    with pytest.raises(
        AttributeError, match="o plugin 'exemplo' não tem o tipo 'xlsx'. Tipos instalados: sql, csv"
    ):
        _ = exemplo.xlsx


def test_missing_plugin_prefix_explains_how_to_install(monkeypatch):
    monkeypatch.setattr(pipeorc.tags, "plugin_type_names", lambda: [])
    with pytest.raises(ImportError, match="nenhum tipo de ação instalado com o prefixo 'exemplo'"):
        from pipeorc.tags import exemplo  # noqa: F401


def test_core_tags_are_reexported():
    for name in ("step", "test", "extract", "transform", "load", "notify", "container", "branch", "wait"):
        assert callable(getattr(pipeorc.tags, name))
