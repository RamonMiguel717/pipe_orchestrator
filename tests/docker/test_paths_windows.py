"""S1-13 — projeto em pasta com espaços e acentos; caminho absoluto do Windows traduzido para o contêiner."""

from __future__ import annotations

import json
import pathlib

import pytest

from pipeorc.sdk.discovery import discover
from pipeorc.server.executors.docker import container_task_json
from tests.docker.test_docker_executor import write_project
from tests.integration.conftest import register_ir, run_and_wait

pytestmark = pytest.mark.docker


def test_project_folder_with_spaces_and_accents(tmp_path, client, live_server):
    path = write_project(tmp_path / "Meus Projetos" / "pipeline de ação")
    register_ir(client, discover(path)["pipelines"][0])
    run = run_and_wait(client, "mista", timeout=180)
    assert run["state"] == "SUCCESS", run
    out = json.loads(
        (live_server.home / "runs" / run["id"] / "no_container" / "attempt-1" / "outputs.json").read_text(
            "utf-8"
        )
    )
    assert out["soma"] == 6 and out["cwd"] == "/work/project"


def test_absolute_windows_path_translation(tmp_path):
    project = tmp_path / "Pasta com espaço" / "ação"
    task = {
        "code": {"kind": "module", "module": "m", "callable": "f", "path": str(project / "sub" / "m.py")},
        "project_dir": str(project),
        "run_dir": str(tmp_path / "runs" / "r1"),
    }
    out = container_task_json(task, "f/attempt-1")
    assert out["code"]["path"] == "/work/project/sub/m.py"
    assert out["project_dir"] == "/work/project"
    assert out["run_dir"] == "/pipeorc/run" and out["attempt_dir"] == "f/attempt-1"
    assert pathlib.PurePosixPath(out["code"]["path"]).is_absolute()
