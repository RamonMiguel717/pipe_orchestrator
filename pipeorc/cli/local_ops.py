"""Operações na máquina local: init, iniciar/parar servidor.

Único módulo da CLI que importa `pipeorc.server`.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx

from pipeorc.config import Settings


def do_init(home: Path | None):
    from pipeorc.server.bootstrap import initialize

    return initialize(home)


def server_alive(settings: Settings, timeout: float = 1.0) -> dict | None:
    try:
        r = httpx.get(settings.base_url + "/api/v1/health", timeout=timeout)
        return r.json() if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


def start_foreground(settings: Settings) -> None:
    import uvicorn

    from pipeorc.server.main import create_app

    app = create_app(settings)
    uvicorn.run(
        app, host=settings.host, port=settings.port, log_level=settings.log_level.lower(), access_log=False
    )


def start_detached(settings: Settings, wait: float = 20.0) -> int:
    """Sobe `python -m pipeorc.server` em processo separado, grava o PID e espera o /health responder."""
    settings.home.mkdir(parents=True, exist_ok=True)
    log = open(settings.home / "server.out.log", "ab")  # noqa: SIM115 - herdado pelo processo filho
    cmd = [
        sys.executable,
        "-m",
        "pipeorc.server",
        "--home",
        str(settings.home),
        "--host",
        settings.host,
        "--port",
        str(settings.port),
    ]
    kwargs: dict = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": log, "close_fds": True}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(cmd, **kwargs)
    settings.pid_path.write_text(str(proc.pid), encoding="utf-8")
    log_hint = settings.home / "server.out.log"
    deadline = time.time() + wait
    while time.time() < deadline:
        if server_alive(settings):
            return proc.pid
        if proc.poll() is not None:
            raise RuntimeError(f"o servidor terminou cedo (código {proc.returncode}); veja {log_hint}")
        time.sleep(0.2)
    raise TimeoutError(f"o servidor não respondeu em {wait:.0f}s; veja {log_hint}")


def read_pid(settings: Settings) -> int | None:
    try:
        return int(settings.pid_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def stop_detached(settings: Settings, wait: float = 10.0) -> bool:
    pid = read_pid(settings)
    if pid is None:
        return False
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)
        else:
            os.kill(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        pass
    deadline = time.time() + wait
    while time.time() < deadline and server_alive(settings, timeout=0.5):
        time.sleep(0.2)
    try:
        settings.pid_path.unlink()
    except OSError:
        pass
    return True
