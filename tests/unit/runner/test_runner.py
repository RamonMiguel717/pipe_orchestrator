"""S0-27 — protocolo do runner (ADR-0009)."""

from __future__ import annotations

import json
import pathlib
import pickle
import subprocess
import textwrap

import pytest

MODULE = """
from pipeorc import step

@step
def dobrar(x, fator=2):
    print(f"dobrando {x}")
    return x * fator

@step
def falhar():
    raise ValueError("deu ruim")

@step
def sair():
    import sys
    sys.exit(3)

@step
def objeto():
    return {1, 2, 3}

@step
def recebe_conjunto(s):
    return sorted(s)
"""


@pytest.fixture
def project(tmp_path: pathlib.Path) -> pathlib.Path:
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "tarefas.py").write_text(textwrap.dedent(MODULE), encoding="utf-8")
    return proj


def _attempt(
    tmp_path: pathlib.Path, task_id: str, code: dict, inputs: dict | None, params: dict | None, project
):
    run_dir = tmp_path / "runs" / "run1"
    workdir = run_dir / task_id / "attempt-1"
    workdir.mkdir(parents=True)
    (workdir / "task.json").write_text(
        json.dumps(
            {
                "task_id": task_id,
                "attempt": 1,
                "code": code,
                "params": params or {},
                "project_dir": str(project) if project else None,
                "run_dir": str(run_dir),
            }
        ),
        encoding="utf-8",
    )
    if inputs is not None:
        (workdir / "inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
    return workdir


def _run(python, workdir):
    return subprocess.run(
        [python, "-u", "-m", "pipeorc.runner", str(workdir)], capture_output=True, text=True, encoding="utf-8"
    )


def _module_code(project, callable_name):
    return {
        "kind": "module",
        "language": "python",
        "module": "tarefas",
        "callable": callable_name,
        "path": str(project / "tarefas.py"),
    }


def test_module_code_success(python, tmp_path, project):
    wd = _attempt(tmp_path, "dobrar", _module_code(project, "dobrar"), {"x": 21}, {"fator": 2}, project)
    r = _run(python, wd)
    assert r.returncode == 0, r.stderr
    assert "dobrando 21" in r.stdout
    assert json.loads((wd / "outputs.json").read_text()) == 42
    assert (wd / "artifacts").is_dir()


def test_inline_code_success(python, tmp_path):
    code = {
        "kind": "inline",
        "language": "python",
        "source": "def soma(a, b):\n    return a + b\n",
        "entrypoint": "soma",
    }
    wd = _attempt(tmp_path, "soma", code, {"a": 1, "b": 2}, None, None)
    r = _run(python, wd)
    assert r.returncode == 0, r.stderr
    assert json.loads((wd / "outputs.json").read_text()) == 3


def test_task_exception_exit_1_with_traceback(python, tmp_path, project):
    wd = _attempt(tmp_path, "falhar", _module_code(project, "falhar"), {}, None, project)
    r = _run(python, wd)
    assert r.returncode == 1
    assert "ValueError: deu ruim" in r.stderr and "falhou com exceção" in r.stderr
    # o traceback começa no código do usuário: sem quadros do runner nem do decorator
    assert "tarefas.py" in r.stderr
    assert "run.py" not in r.stderr and "tags.py" not in r.stderr
    assert not (wd / "outputs.json").exists()


def test_sys_exit_nonzero_is_task_error(python, tmp_path, project):
    wd = _attempt(tmp_path, "sair", _module_code(project, "sair"), {}, None, project)
    r = _run(python, wd)
    assert r.returncode == 1 and "sys.exit(3)" in r.stderr


def test_protocol_errors_exit_2(python, tmp_path, project):
    missing = tmp_path / "vazio"
    missing.mkdir()
    r = _run(python, missing)
    assert r.returncode == 2 and "task.json não encontrado" in r.stderr

    wd = _attempt(tmp_path, "x", _module_code(project, "nao_existe"), {}, None, project)
    r = _run(python, wd)
    assert r.returncode == 2 and "não existe" in r.stderr

    wd2 = _attempt(tmp_path, "y", {"kind": "inline", "source": "x = 1", "entrypoint": "f"}, {}, None, None)
    r = _run(python, wd2)
    assert r.returncode == 2 and "entrypoint 'f'" in r.stderr

    r = subprocess.run([python, "-m", "pipeorc.runner"], capture_output=True, text=True)
    assert r.returncode == 2


def test_non_serializable_output_becomes_pickle_artifact_and_can_be_input(python, tmp_path, project):
    wd = _attempt(tmp_path, "objeto", _module_code(project, "objeto"), {}, None, project)
    r = _run(python, wd)
    assert r.returncode == 0, r.stderr
    ref = json.loads((wd / "outputs.json").read_text())
    assert ref["$artifact"] == "objeto/attempt-1/artifacts/output.pkl" and ref["format"] == "pickle"
    with (wd.parent.parent / ref["$artifact"]).open("rb") as fh:
        assert pickle.load(fh) == {1, 2, 3}

    wd2 = _attempt(
        tmp_path, "recebe_conjunto", _module_code(project, "recebe_conjunto"), {"s": ref}, None, project
    )
    r = _run(python, wd2)
    assert r.returncode == 0, r.stderr
    assert json.loads((wd2 / "outputs.json").read_text()) == [1, 2, 3]


def test_runner_sets_environment(python, tmp_path):
    code = {
        "kind": "inline",
        "source": "import os\ndef f():\n    a = os.environ['PIPEORC_ARTIFACTS']\n"
        "    return [os.environ['PIPEORC_TASK_ID'], os.path.basename(a)]\n",
        "entrypoint": "f",
    }
    wd = _attempt(tmp_path, "env", code, {}, None, None)
    r = _run(python, wd)
    assert r.returncode == 0, r.stderr
    assert json.loads((wd / "outputs.json").read_text()) == ["env", "artifacts"]
