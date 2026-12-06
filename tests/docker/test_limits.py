"""S1-08 — limites de CPU e memória aplicados (inspect); S0-31 — estourar a memória não derruba o servidor."""

from __future__ import annotations

import asyncio

import pytest

from pipeorc.doctor import LABEL_RUN
from pipeorc.server.executors import DockerExecutor
from tests.docker.conftest import PY_IMAGE, LogSink, make_ctx
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

pytestmark = pytest.mark.docker

CGROUP = """
import time
def limites():
    mem = open("/sys/fs/cgroup/memory.max").read().strip()
    cpu = open("/sys/fs/cgroup/cpu.max").read().strip()
    time.sleep(3)
    return {"mem": mem, "cpu": cpu}
"""


async def test_limits_applied(tmp_path, docker_client):
    executor = DockerExecutor(tmp_path / "home-lim", memory="256m", cpus=0.5)
    ctx = make_ctx(tmp_path, CGROUP, "limites", run_id="limites1")
    task = asyncio.create_task(executor.run(ctx, LogSink()))
    host_config = None
    for _ in range(100):
        found = docker_client.containers.list(filters={"label": f"{LABEL_RUN}=limites1"})
        if found:
            host_config = found[0].attrs["HostConfig"]
            break
        await asyncio.sleep(0.1)
    result = await task
    assert result.ok
    assert host_config is not None, "contêiner não apareceu durante o passo"
    assert host_config["Memory"] == 256 * 1024 * 1024
    assert host_config["MemorySwap"] == 256 * 1024 * 1024
    assert host_config["NanoCpus"] == 500_000_000
    import json

    out = json.loads((ctx.workdir / "outputs.json").read_text(encoding="utf-8"))
    assert out == {"mem": str(256 * 1024 * 1024), "cpu": "50000 100000"}


def test_defaults_are_1g_and_1cpu(tmp_path):
    executor = DockerExecutor(tmp_path)
    assert (executor.memory, executor.cpus, executor.keep_failed) == ("1g", 1.0, False)


EAT = """
def comer():
    blocos = []
    for _ in range(40):
        blocos.append(bytearray(16 * 1024 * 1024))
    return len(blocos)
"""


def test_memory_exceeded_fails_task_not_server(server_factory):
    handle = server_factory(docker_memory="128m")
    with handle.client() as client:
        ir = inline_pipeline(
            "gula", [("comer", "step", EAT, {"executor": {"kind": "docker", "image": PY_IMAGE}})]
        )
        register_ir(client, ir)
        run = run_and_wait(client, "gula", timeout=120)
        assert run["state"] == "FAILED"
        task = client.get(f"/runs/{run['id']}/tasks").json()[0]
        assert task["error"] == "o contêiner excedeu o limite de memória (128m) e foi encerrado"
        assert client.get("/health").status_code == 200
        again = run_and_wait(client, "gula", timeout=120)
        assert again["state"] == "FAILED", "o servidor segue atendendo depois do estouro"
