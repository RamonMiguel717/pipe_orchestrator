"""Executor Local: `python -m pipeorc.runner <workdir>` em subprocesso, com logs em streaming e timeout."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pipeorc
from pipeorc.server.executors.base import AttemptContext, AttemptResult, ExecutorHealth, OnLog


def package_parent() -> Path:
    """Diretório que contém o pacote `pipeorc` (entra no PYTHONPATH do interpretador do projeto)."""
    return Path(pipeorc.__file__).resolve().parent.parent


class LocalExecutor:
    kind = "local"

    def __init__(self, python: str | None = None):
        self.python = python or sys.executable
        self._procs: dict[str, asyncio.subprocess.Process] = {}

    async def run(self, ctx: AttemptContext, on_log: OnLog) -> AttemptResult:
        env = dict(os.environ)
        env.update(ctx.env)
        env["PYTHONPATH"] = os.pathsep.join(
            p for p in (str(package_parent()), env.get("PYTHONPATH", "")) if p
        )
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PIPEORC_RUN_ID"] = ctx.run_id

        kwargs: dict = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True

        proc = await asyncio.create_subprocess_exec(
            self.python,
            "-u",
            "-m",
            "pipeorc.runner",
            str(ctx.workdir),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=str(ctx.project_dir or ctx.workdir),
            env=env,
            **kwargs,
        )
        self._procs[ctx.attempt_key] = proc
        timed_out = False

        async def pump() -> None:
            assert proc.stdout is not None
            while True:
                line = await proc.stdout.readline()
                if not line:
                    break
                await on_log(line.decode("utf-8", errors="replace").rstrip("\r\n"))

        pump_task = asyncio.create_task(pump())
        try:
            if ctx.timeout_s:
                try:
                    await asyncio.wait_for(proc.wait(), timeout=ctx.timeout_s)
                except TimeoutError:
                    timed_out = True
                    await self._kill(proc)
            else:
                await proc.wait()
            await asyncio.wait_for(pump_task, timeout=5)
        except TimeoutError:
            pump_task.cancel()
            await asyncio.gather(pump_task, return_exceptions=True)
        finally:
            self._procs.pop(ctx.attempt_key, None)
            # D-8: no Windows (Proactor), um transporte de subprocesso coletado depois que o loop fecha gera
            # "unclosed transport". Fechar aqui, com o processo já encerrado, só libera os pipes.
            transport = getattr(proc, "_transport", None)
            if transport is not None and proc.returncode is not None:
                transport.close()
        code = proc.returncode if proc.returncode is not None else -1
        return AttemptResult(exit_code=code, timed_out=timed_out)

    async def cancel(self, attempt_key: str) -> None:
        proc = self._procs.get(attempt_key)
        if proc is not None:
            await self._kill(proc)

    async def health(self) -> ExecutorHealth:
        return ExecutorHealth(
            "local", "ready", f"Executor Local pronto ({self.python})", {"python": self.python}
        )

    @staticmethod
    async def _kill(proc: asyncio.subprocess.Process) -> None:
        if proc.returncode is not None:
            return
        try:
            if sys.platform == "win32":
                killer = await asyncio.create_subprocess_exec(
                    "taskkill",
                    "/F",
                    "/T",
                    "/PID",
                    str(proc.pid),
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await killer.wait()
            else:
                import signal

                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass
        try:
            await asyncio.wait_for(proc.wait(), timeout=5)
        except TimeoutError:
            proc.kill()
