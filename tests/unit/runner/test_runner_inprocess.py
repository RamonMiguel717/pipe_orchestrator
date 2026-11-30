"""S0-27 — runner chamado em processo (cobertura das funções internas; o contrato real é por subprocesso)."""

from __future__ import annotations

import json
import os
import pathlib
import sys
import textwrap

import pytest

from pipeorc.runner import run as runner

MODULE = """
from pipeorc import step

@step
def soma(a, b=1):
    print("somando")
    return a + b

@step
def conjunto():
    return {3, 1}

@step
def explode():
    raise RuntimeError("boom")
"""


@pytest.fixture(autouse=True)
def _isolate_runner_env(monkeypatch):
    """O runner em processo grava PIPEORC_* e muda o diretório atual: tudo volta ao fim de cada teste.

    `setenv` (e não `delenv`) faz o monkeypatch lembrar que a variável não existia e removê-la depois,
    mesmo que o runner a tenha sobrescrito.
    """
    for var in ("PIPEORC_TASK_ID", "PIPEORC_WORKDIR", "PIPEORC_ARTIFACTS"):
        monkeypatch.setenv(var, "")
    monkeypatch.chdir(os.getcwd())


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    cwd = os.getcwd()
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "mod_runner.py").write_text(textwrap.dedent(MODULE), encoding="utf-8")
    yield proj
    os.chdir(cwd)
    sys.modules.pop("mod_runner", None)


def _attempt(tmp_path, task_id, code, inputs=None, params=None, project=None):
    run_dir = tmp_path / "run"
    wd = run_dir / task_id / "attempt-1"
    wd.mkdir(parents=True)
    (wd / "task.json").write_text(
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
        (wd / "inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
    return wd


def _module(project, name):
    return {
        "kind": "module",
        "module": "mod_runner",
        "callable": name,
        "path": str(project / "mod_runner.py"),
    }


def test_module_with_params_and_inputs(workspace, tmp_path, capsys):
    wd = _attempt(tmp_path, "soma", _module(workspace, "soma"), {"a": 2}, {"b": 5}, workspace)
    assert runner.run(wd) == 0
    assert json.loads((wd / "outputs.json").read_text()) == 7
    assert "somando" in capsys.readouterr().out


def test_relative_module_path_resolved_from_project(workspace, tmp_path):
    code = {"kind": "module", "module": "mod_runner", "callable": "soma", "path": "mod_runner.py"}
    wd = _attempt(tmp_path, "soma", code, {"a": 1}, None, workspace)
    assert runner.run(wd) == 0


def test_artifact_roundtrip_in_process(workspace, tmp_path):
    wd = _attempt(tmp_path, "conjunto", _module(workspace, "conjunto"), {}, None, workspace)
    assert runner.run(wd) == 0
    ref = json.loads((wd / "outputs.json").read_text())
    assert ref["format"] == "pickle" and ref["type"] == "set"
    loaded = runner._resolve_input(ref, tmp_path / "run")
    assert loaded == {1, 3}
    json_ref_path = tmp_path / "run" / "x.json"
    json_ref_path.write_text("[1, 2]", encoding="utf-8")
    assert runner._resolve_input({"$artifact": "x.json", "format": "json"}, tmp_path / "run") == [1, 2]
    with pytest.raises(runner.ProtocolError):
        runner._resolve_input({"$artifact": "x", "format": "zip"}, tmp_path / "run")


@pytest.mark.parametrize(
    "code, fragment",
    [
        ({"kind": "module", "module": "m", "callable": "f", "path": "nao_existe.py"}, "não encontrado"),
        ({"kind": "inline", "source": "x = 1", "entrypoint": "f"}, "entrypoint 'f'"),
        ({"kind": "wasm", "source": ""}, "desconhecido"),
    ],
)
def test_protocol_errors_in_process(tmp_path, code, fragment):
    wd = _attempt(tmp_path, "t", code, {})
    with pytest.raises(runner.ProtocolError) as ei:
        runner.run(wd)
    assert fragment in str(ei.value)


def test_main_maps_exceptions_to_exit_codes(workspace, tmp_path, capsys):
    wd = _attempt(tmp_path, "explode", _module(workspace, "explode"), {}, None, workspace)
    assert runner.main([str(wd)]) == runner.EXIT_TASK_ERROR
    assert "RuntimeError: boom" in capsys.readouterr().err
    assert runner.main([]) == runner.EXIT_PROTOCOL
    assert runner.main([str(tmp_path / "nada")]) == runner.EXIT_PROTOCOL
    bad = tmp_path / "bad" / "t" / "attempt-1"
    bad.mkdir(parents=True)
    (bad / "task.json").write_text("{", encoding="utf-8")
    assert runner.main([str(bad)]) == runner.EXIT_PROTOCOL
    nocode = tmp_path / "nocode" / "t" / "attempt-1"
    nocode.mkdir(parents=True)
    (nocode / "task.json").write_text(json.dumps({"task_id": "t"}), encoding="utf-8")
    assert runner.main([str(nocode)]) == runner.EXIT_PROTOCOL


def test_sys_exit_zero_is_success(tmp_path):
    code = {"kind": "inline", "source": "import sys\ndef f():\n    sys.exit(0)\n", "entrypoint": "f"}
    wd = _attempt(tmp_path, "z", code, {})
    assert runner.main([str(wd)]) == runner.EXIT_OK


def test_inline_callable_sees_pipeorc_tags(tmp_path):
    code = {
        "kind": "inline",
        "source": "from pipeorc import step\n@step\ndef f(x):\n    return x * 2\n",
        "entrypoint": "f",
    }
    wd = _attempt(tmp_path, "f", code, {"x": 21})
    assert runner.run(wd) == 0 and json.loads((wd / "outputs.json").read_text()) == 42


def test_output_relpath_uses_forward_slashes(tmp_path):
    code = {"kind": "inline", "source": "def f():\n    return object()\n", "entrypoint": "f"}
    wd = _attempt(tmp_path, "obj", code, {})
    assert runner.run(wd) == 0
    ref = json.loads((wd / "outputs.json").read_text())
    assert "\\" not in ref["$artifact"] and pathlib.Path(tmp_path / "run" / ref["$artifact"]).exists()
