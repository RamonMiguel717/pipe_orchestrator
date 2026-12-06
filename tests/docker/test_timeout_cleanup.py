"""S1-07 — timeout mata o contêiner (FAILED, motivo timeout); remoção ao fim; opção de manter em falha."""

from __future__ import annotations

import time

import pytest

from pipeorc.doctor import LABEL_RUN
from pipeorc.server.executors import DockerExecutor
from tests.docker.conftest import PY_IMAGE, LogSink, make_ctx
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

pytestmark = pytest.mark.docker


def _containers(docker_client, run_id: str) -> list:
    return docker_client.containers.list(all=True, filters={"label": f"{LABEL_RUN}={run_id}"})


async def test_timeout_kills_and_removes(tmp_path, executor, docker_client):
    ctx = make_ctx(
        tmp_path, "import time\ndef dorme():\n    time.sleep(60)\n", "dorme", timeout_s=2, run_id="timeout1"
    )
    t0 = time.time()
    result = await executor.run(ctx, LogSink())
    assert result.timed_out and not result.ok
    assert time.time() - t0 < 30
    assert _containers(docker_client, "timeout1") == []


async def test_success_and_failure_are_removed(tmp_path, executor, docker_client):
    ok = await executor.run(
        make_ctx(tmp_path / "a", "def a():\n    return 1\n", "a", run_id="limpa-ok"), LogSink()
    )
    bad = await executor.run(
        make_ctx(tmp_path / "b", "def b():\n    raise ValueError('x')\n", "b", run_id="limpa-bad"), LogSink()
    )
    assert ok.ok and bad.exit_code == 1
    assert _containers(docker_client, "limpa-ok") == [] and _containers(docker_client, "limpa-bad") == []


async def test_keep_failed_container_for_debugging(tmp_path, docker_client):
    executor = DockerExecutor(tmp_path / "home-keep", keep_failed=True)
    logs = LogSink()
    bad = await executor.run(
        make_ctx(tmp_path, "def b():\n    raise ValueError('x')\n", "b", run_id="mantem1"), logs
    )
    kept = _containers(docker_client, "mantem1")
    try:
        assert bad.exit_code == 1
        assert len(kept) == 1 and kept[0].status == "exited"
        assert "Contêiner mantido para depuração" in logs.lines[-1]
    finally:
        for c in kept:
            c.remove(force=True)


def test_timeout_marks_task_failed(client):
    ir = inline_pipeline(
        "lento",
        [
            (
                "dorme",
                "step",
                "import time\ndef dorme():\n    time.sleep(60)\n",
                {"timeout_s": 2, "executor": {"kind": "docker", "image": PY_IMAGE}},
            )
        ],
    )
    register_ir(client, ir)
    run = run_and_wait(client, "lento", timeout=90)
    assert run["state"] == "FAILED"
    task = client.get(f"/runs/{run['id']}/tasks").json()[0]
    assert task["state"] == "FAILED" and task["error"] == "tempo limite de 2s excedido"
