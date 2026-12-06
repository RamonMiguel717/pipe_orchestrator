"""S1-09 — rótulos nos contêineres; `pipeorc doctor` lista os esquecidos e oferece limpeza."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import uuid

import pytest

from pipeorc.doctor import LABEL_ATTEMPT, LABEL_HOME, LABEL_MANAGED, LABEL_RUN, LABEL_TASK, home_label
from pipeorc.server.bootstrap import initialize
from pipeorc.server.executors import DockerExecutor
from tests.docker.conftest import LogSink, make_ctx

pytestmark = pytest.mark.docker


async def test_labels_during_run(tmp_path, docker_client):
    home = tmp_path / "home-rot"
    executor = DockerExecutor(home)
    ctx = make_ctx(tmp_path, "import time\ndef r():\n    time.sleep(3)\n", "r", run_id="rotulo1")
    task = asyncio.create_task(executor.run(ctx, LogSink()))
    labels = None
    for _ in range(100):
        found = docker_client.containers.list(filters={"label": f"{LABEL_RUN}=rotulo1"})
        if found:
            labels = found[0].labels
            break
        await asyncio.sleep(0.1)
    assert (await task).ok
    assert labels == {
        **labels,
        LABEL_MANAGED: "1",
        LABEL_HOME: home_label(home),
        LABEL_RUN: "rotulo1",
        LABEL_TASK: "r",
        LABEL_ATTEMPT: "1",
    }


def _doctor(home, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pipeorc.cli.main", "doctor", "--home", str(home), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "PIPEORC_HOME": str(home)},
    )


async def test_doctor_lists_and_cleans_orphans(tmp_path, docker_client):
    home = tmp_path / "home-orf"
    initialize(home)
    executor = DockerExecutor(home, keep_failed=True)
    run_id = f"orfao-{uuid.uuid4().hex[:8]}"
    bad = await executor.run(
        make_ctx(tmp_path, "def b():\n    raise SystemExit(3)\n", "b", run_id=run_id), LogSink()
    )
    assert bad.exit_code == 1
    listed = _doctor(home, "--json")
    assert listed.returncode == 0, listed.stderr
    rows = {r["name"]: r for r in json.loads(listed.stdout)}
    orphans = rows["containers"]["data"]["orphans"]
    assert rows["containers"]["status"] == "warn"
    assert [(o["run_id"], o["task_id"], o["status"]) for o in orphans] == [(run_id, "b", "exited")]
    assert "pipeorc doctor --clean" in rows["containers"]["message"]
    cleaned = _doctor(home, "--clean", "--yes")
    assert cleaned.returncode == 0, cleaned.stderr
    assert "1 contêiner(es) removido(s)." in cleaned.stdout
    assert docker_client.containers.list(all=True, filters={"label": f"{LABEL_RUN}={run_id}"}) == []
    after = {r["name"]: r for r in json.loads(_doctor(home, "--json").stdout)}
    assert after["containers"]["status"] == "ok"
