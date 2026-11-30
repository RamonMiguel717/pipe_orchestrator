"""S0-28 — executor Local: subprocesso com interpretador configurável, logs em streaming, timeout."""

from __future__ import annotations

import json
import pathlib
import sys
import time

import pytest

from pipeorc.server.executors import AttemptContext, LocalExecutor


def _prepare(
    tmp_path: pathlib.Path, source: str, entrypoint: str, timeout_s: int | None = None
) -> AttemptContext:
    run_dir = tmp_path / "run"
    workdir = run_dir / entrypoint / "attempt-1"
    workdir.mkdir(parents=True)
    (workdir / "task.json").write_text(
        json.dumps(
            {
                "task_id": entrypoint,
                "attempt": 1,
                "code": {"kind": "inline", "language": "python", "source": source, "entrypoint": entrypoint},
                "params": {},
                "project_dir": None,
                "run_dir": str(run_dir),
            }
        ),
        encoding="utf-8",
    )
    (workdir / "inputs.json").write_text("{}", encoding="utf-8")
    return AttemptContext(
        run_id="r",
        task_id=entrypoint,
        attempt=1,
        workdir=workdir,
        run_dir=run_dir,
        project_dir=None,
        timeout_s=timeout_s,
    )


@pytest.mark.asyncio
async def test_streams_logs_before_completion(tmp_path):
    src = (
        "import time\ndef s():\n    for i in range(3):\n"
        "        print(f'l{i}', flush=True)\n        time.sleep(0.4)\n    return 1\n"
    )
    ctx = _prepare(tmp_path, src, "s")
    stamps: list[float] = []

    async def on_log(line: str) -> None:
        stamps.append(time.time())

    ex = LocalExecutor(python=sys.executable)
    t0 = time.time()
    result = await ex.run(ctx, on_log)
    assert result.ok and result.exit_code == 0
    assert len(stamps) == 3
    assert stamps[0] - t0 < (time.time() - t0) - 0.5, "a primeira linha chegou só no fim"
    assert json.loads((ctx.workdir / "outputs.json").read_text()) == 1


@pytest.mark.asyncio
async def test_timeout_kills_process(tmp_path):
    ctx = _prepare(tmp_path, "import time\ndef s():\n    time.sleep(30)\n", "s", timeout_s=1)
    ex = LocalExecutor()
    t0 = time.time()
    result = await ex.run(ctx, lambda _line: _none())
    assert result.timed_out and not result.ok
    assert time.time() - t0 < 10


@pytest.mark.asyncio
async def test_uses_configured_interpreter(tmp_path):
    ctx = _prepare(tmp_path, "import sys\ndef s():\n    return sys.executable\n", "s")
    ex = LocalExecutor(python=sys.executable)
    result = await ex.run(ctx, lambda _line: _none())
    assert result.ok
    assert (
        pathlib.Path(json.loads((ctx.workdir / "outputs.json").read_text())).resolve()
        == pathlib.Path(sys.executable).resolve()
    )

    bad = LocalExecutor(python=str(tmp_path / "nao_existe.exe"))
    with pytest.raises(FileNotFoundError):
        await bad.run(_prepare(tmp_path / "b", "def s():\n    return 1\n", "s"), lambda _line: _none())


@pytest.mark.asyncio
async def test_health():
    h = await LocalExecutor().health()
    assert h.kind == "local" and h.status == "ready"


async def _none() -> None:
    return None


@pytest.mark.asyncio
async def test_inherited_pipeorc_vars_do_not_leak_into_task(tmp_path, monkeypatch):
    """Regressão: PIPEORC_WORKDIR herdado do ambiente do servidor apontava a tarefa para outra tentativa."""
    monkeypatch.setenv("PIPEORC_WORKDIR", str(tmp_path / "tentativa-antiga"))
    monkeypatch.setenv("PIPEORC_TASK_ID", "outra")
    src = "import os\ndef s():\n    return [os.environ['PIPEORC_WORKDIR'], os.environ['PIPEORC_TASK_ID']]\n"
    ctx = _prepare(tmp_path, src, "s")
    result = await LocalExecutor().run(ctx, lambda _line: _none())
    assert result.ok
    workdir, task_id = json.loads((ctx.workdir / "outputs.json").read_text())
    assert pathlib.Path(workdir).resolve() == ctx.workdir.resolve() and task_id == "s"
