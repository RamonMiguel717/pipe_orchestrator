"""S0-16 — descoberta em subprocesso: o módulo nunca entra no processo chamador; erros com código claro."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import textwrap

import pytest


def _run_discovery(python: str, path: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [python, "-m", "pipeorc.sdk.discovery", str(path)], capture_output=True, text=True, encoding="utf-8"
    )


def test_discovery_output_is_utf8_whatever_the_console(python, tmp_path):
    """Windows: com o console em cp1252, um acento na descrição quebrava o `pipeorc register`."""
    mod = tmp_path / "com_acento.py"
    mod.write_text(
        textwrap.dedent(
            """
            from pipeorc import pipeline, step

            @step
            def a(rotulo):
                return 1

            @pipeline
            def p():
                \"\"\"Extração diária das reclamações.\"\"\"
                a(rotulo="relatório")
            """
        ),
        encoding="utf-8",
    )
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env["PYTHONIOENCODING"] = "cp1252"  # o padrão do console do Windows, em qualquer sistema
    r = subprocess.run(
        [python, "-m", "pipeorc.sdk.discovery", str(mod)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    assert r.returncode == 0, r.stderr
    ir = json.loads(r.stdout)["pipelines"][0]
    assert ir["pipeline"]["description"] == "Extração diária das reclamações."
    assert ir["tasks"][0]["params"] == {"rotulo": "relatório"}


def test_discovery_subprocess_outputs_ir(python, exemplo_etl):
    r = _run_discovery(python, exemplo_etl)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["pipelines"][0]["pipeline"]["name"] == "etl_vendas" and data["warnings"] == []


def test_module_runs_in_another_process(python, tmp_path):
    marker = tmp_path / "pid.txt"
    mod = tmp_path / "grava_pid.py"
    mod.write_text(
        textwrap.dedent(
            f"""
            import os, pathlib
            pathlib.Path({str(marker)!r}).write_text(str(os.getpid()))
            from pipeorc import pipeline, step

            @step
            def a():
                return 1

            @pipeline
            def p():
                a()
            """
        ),
        encoding="utf-8",
    )
    r = _run_discovery(python, mod)
    assert r.returncode == 0, r.stderr
    assert int(marker.read_text()) != os.getpid()


@pytest.mark.parametrize(
    "body, code, fragment",
    [
        (
            "from pipeorc import pipeline, step\n@step\ndef a(x): ...\n@pipeline\ndef p():\n    a(1, 2)\n",
            3,
            "não bate com a assinatura",
        ),
        ("import modulo_que_nao_existe\n", 4, "ModuleNotFoundError"),
        ("def f(:\n", 4, "SyntaxError"),
    ],
)
def test_discovery_error_codes(python, tmp_path, body, code, fragment):
    mod = tmp_path / "ruim.py"
    mod.write_text(body, encoding="utf-8")
    r = _run_discovery(python, mod)
    assert r.returncode == code, (r.returncode, r.stderr)
    assert fragment in r.stderr
    assert r.stdout == ""
