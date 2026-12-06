"""S1-15 — contrato do Executor: Local e Docker passam no mesmo conjunto de testes de comportamento."""

from __future__ import annotations

import asyncio
import json
import sys
import time

import pytest

from pipeorc.server.executors import DockerExecutor, LocalExecutor
from tests.docker.conftest import LogSink, make_ctx

PARAMS = [
    pytest.param("local", id="local"),
    pytest.param("docker", id="docker", marks=pytest.mark.docker),
]


@pytest.fixture(params=PARAMS)
def executor(request, tmp_path):
    if request.param == "local":
        return LocalExecutor(python=sys.executable)
    return DockerExecutor(tmp_path / "home-contrato")


async def test_success_writes_outputs_and_logs(tmp_path, executor):
    ctx = make_ctx(
        tmp_path,
        "def soma(a, b):\n    print('somando', flush=True)\n    return a + b\n",
        "soma",
        inputs={"a": 2, "b": 3},
    )
    logs = LogSink()
    result = await executor.run(ctx, logs)
    assert result.ok and result.exit_code == 0 and result.error is None
    assert json.loads((ctx.workdir / "outputs.json").read_text()) == 5
    assert "somando" in logs.lines


async def test_exception_is_exit_1_with_user_traceback(tmp_path, executor):
    ctx = make_ctx(tmp_path, "def quebra():\n    raise ValueError('dados ruins')\n", "quebra")
    logs = LogSink()
    result = await executor.run(ctx, logs)
    assert result.exit_code == 1 and not result.ok
    assert "ValueError: dados ruins" in logs.text
    assert "pipeorc/runner" not in logs.text.replace("\\", "/"), "traceback começa no código do usuário"


async def test_timeout(tmp_path, executor):
    ctx = make_ctx(tmp_path, "import time\ndef dorme():\n    time.sleep(60)\n", "dorme", timeout_s=2)
    t0 = time.time()
    result = await executor.run(ctx, LogSink())
    assert result.timed_out and not result.ok
    assert time.time() - t0 < 30


async def test_cancel_stops_attempt(tmp_path, executor):
    ctx = make_ctx(
        tmp_path, "import time\ndef dorme():\n    print('começou', flush=True)\n    time.sleep(60)\n", "dorme"
    )
    logs = LogSink()
    task = asyncio.create_task(executor.run(ctx, logs))
    for _ in range(300):
        if "começou" in logs.lines:
            break
        await asyncio.sleep(0.1)
    t0 = time.time()
    await executor.cancel(ctx.attempt_key)
    result = await task
    assert not result.ok
    assert time.time() - t0 < 15


async def test_health_is_ready(executor):
    health = await executor.health()
    assert health.kind == executor.kind and health.status == "ready" and health.message


async def test_cancel_unknown_attempt_is_noop(executor):
    await executor.cancel("nao/existe/1")
