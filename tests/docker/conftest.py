"""Fixtures dos testes com Docker real (marcados `docker`; pulam com motivo sem Docker pronto)."""

from __future__ import annotations

import json
import pathlib
from datetime import datetime
from typing import Any

import pytest

from pipeorc.server.executors import AttemptContext, DockerExecutor
from tests.integration.conftest import client, home, live_server, server_factory  # noqa: F401

PY_IMAGE = "python:3.12-slim"
ALPINE = "alpine:3.20"


@pytest.fixture(scope="session")
def docker_client() -> Any:
    import docker

    return docker.from_env(timeout=60)


@pytest.fixture
def executor(tmp_path: pathlib.Path) -> DockerExecutor:
    return DockerExecutor(tmp_path / "exec-home")


def make_ctx(
    tmp_path: pathlib.Path,
    source: str | None,
    entrypoint: str,
    *,
    image: str = PY_IMAGE,
    task_type: str = "step",
    params: dict[str, Any] | None = None,
    env: dict[str, str] | None = None,
    timeout_s: int | None = None,
    inputs: dict[str, Any] | None = None,
    run_id: str = "testrun0",
    events: list[tuple[str, dict[str, Any]]] | None = None,
) -> AttemptContext:
    """Diretório de tentativa no formato que o Engine prepara (task.json, inputs.json)."""
    run_dir = tmp_path / "runs" / run_id
    workdir = run_dir / entrypoint / "attempt-1"
    (workdir / "artifacts").mkdir(parents=True)
    code = (
        {"kind": "inline", "language": "python", "source": source, "entrypoint": entrypoint}
        if source is not None
        else None
    )
    task = {
        "task_id": entrypoint,
        "attempt": 1,
        "code": code,
        "params": params or {},
        "project_dir": None,
        "run_dir": str(run_dir),
        "timeout_s": timeout_s,
    }
    (workdir / "task.json").write_text(json.dumps(task), encoding="utf-8")
    (workdir / "inputs.json").write_text(json.dumps(inputs or {}), encoding="utf-8")

    def on_event(kind: str, **payload: Any) -> None:
        if events is not None:
            events.append((kind, payload))

    return AttemptContext(
        run_id=run_id,
        task_id=entrypoint,
        attempt=1,
        workdir=workdir,
        run_dir=run_dir,
        project_dir=None,
        timeout_s=timeout_s,
        env=env or {},
        executor_spec={"kind": "docker", "image": image, "env": {}},
        task_type=task_type,
        on_event=on_event,
    )


class LogSink:
    """Guarda as linhas e o horário de cada uma: o informado pelo executor ou, sem ele, o da chegada."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.stamps: list[float] = []

    async def __call__(self, line: str, ts: datetime | None = None) -> None:
        import time

        self.lines.append(line)
        self.stamps.append(ts.timestamp() if ts is not None else time.time())

    @property
    def text(self) -> str:
        return "\n".join(self.lines)
