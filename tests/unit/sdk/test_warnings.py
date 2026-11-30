"""S0-17 — avisos da descoberta: chamada sem tag no corpo e passo solto."""

from __future__ import annotations

import pathlib
import textwrap

from pipeorc.sdk.discovery import discover


def _write(tmp_path: pathlib.Path, body: str) -> pathlib.Path:
    p = tmp_path / "mod_avisos.py"
    p.write_text(textwrap.dedent(body), encoding="utf-8")
    return p


def test_untagged_call_and_isolated_step(tmp_path):
    path = _write(
        tmp_path,
        """
        from pipeorc import pipeline, step

        def sem_tag():
            return 1

        @step
        def a():
            return 1

        @step
        def b(x):
            return x

        @step
        def solto():
            return 0

        @pipeline
        def p():
            sem_tag()
            x = a()
            b(x)
            solto()
            print("ok")
        """,
    )
    result = discover(path)
    warnings = "\n".join(result["warnings"])
    assert "'sem_tag'" in warnings and "roda no momento do registro" in warnings
    assert "passo 'solto'" in warnings and "wait_for" in warnings
    assert "'print'" not in warnings  # builtins não geram aviso
    assert "passo 'a'" not in warnings  # fonte consumida não é 'solta'


def test_no_warnings_for_clean_pipeline(exemplo_etl):
    assert discover(exemplo_etl)["warnings"] == []


def test_secret_helper_does_not_warn(tmp_path):
    """Regressão (Sprint 2): `secret(...)` no corpo da pipeline gerava o aviso de "função sem tag"."""
    path = _write(
        tmp_path,
        """
        from pipeorc import load, pipeline, secret
        from pipeorc import secret as segredo

        @load
        def gravar(senha, token):
            return 1

        @pipeline
        def p():
            gravar(secret("DB_SENHA"), segredo("API_TOKEN"))
        """,
    )
    assert discover(path)["warnings"] == []
