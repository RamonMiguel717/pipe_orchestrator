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

from pipeorc import maintenance
from pipeorc.config import Settings

STOP_WAIT_S = 15.0  # o servidor dá 3 s às conexões abertas e ainda encerra os runs em andamento
PID_SLACK_S = 5.0  # folga entre criar o processo e gravar o server.pid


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
    from pipeorc.server.main import serve

    serve(settings)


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


def ask_to_stop(settings: Settings) -> bool:
    """Pede ao servidor que encerre sozinho (o mesmo pedido do botão Parar da interface)."""
    if not settings.token:
        return False
    try:
        r = httpx.post(
            settings.base_url + "/api/v1/system:stop",
            headers={"Authorization": f"Bearer {settings.token}"},
            timeout=5.0,
        )
    except httpx.HTTPError:
        return False
    return r.status_code == 202


def pid_is_server(pid: int, written_at: float) -> bool:
    """O PID lido do server.pid ainda é do servidor que o gravou?

    O arquivo é gravado logo depois de criar o processo. Se o servidor morreu sem apagar o arquivo, o sistema
    pode dar o mesmo número a outro programa, e esse programa terá sido criado depois do arquivo."""
    if not maintenance.pid_alive(pid):
        return False
    started = maintenance.process_started_at(pid)
    if started is None:
        return sys.platform != "win32"  # sem /proc (macOS) não há como conferir: vale o comportamento antigo
    return started <= written_at + PID_SLACK_S


def kill_tree(pid: int) -> None:
    try:
        if sys.platform == "win32":
            # /T: o PID é o do lançador do venv; o servidor de verdade e os passos em execução são filhos dele
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)
        else:
            os.kill(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        pass


def _wait(done, seconds: float) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if done():
            return True
        time.sleep(0.2)
    return bool(done())


def stop_detached(settings: Settings, wait: float = STOP_WAIT_S) -> str:
    """Para o servidor: primeiro pede que ele encerre sozinho; só mata o processo se isso não resolver, e só
    depois de conferir que o PID guardado ainda é o dele.

    Devolve "stopped" (parou), "stale" (o server.pid era de um processo que não é mais o servidor; foi só
    apagado) ou "none" (nada a parar por aqui)."""
    pid = read_pid(settings)
    try:
        written_at = settings.pid_path.stat().st_mtime
    except OSError:
        written_at = 0.0

    def down() -> bool:
        return server_alive(settings, timeout=0.5) is None

    stopped = not down() and ask_to_stop(settings) and _wait(down, wait)
    if pid is None:
        return "stopped" if stopped else "none"

    result = "stopped" if stopped else "stale"
    if pid_is_server(pid, written_at):
        # depois do pedido, o processo ainda leva um instante para sair; se não sair (ou se não atendeu), mata
        if not (stopped and _wait(lambda: not maintenance.pid_alive(pid), 10)):
            kill_tree(pid)
            _wait(down, 10)
        result = "stopped"
    try:
        settings.pid_path.unlink()
    except OSError:
        pass
    return result


def reset_cli_token(settings: Settings) -> str:
    """Revoga o token atual da CLI (se existir), cria outro e grava no config.toml. Acesso local ao banco."""
    from pipeorc.config import write_config
    from pipeorc.server.security import generate_token, hash_token
    from pipeorc.server.storage import repo
    from pipeorc.server.storage.db import make_engine, make_session_factory, run_migrations

    engine = make_engine(settings.db_url)
    run_migrations(engine)
    new_token = generate_token()
    with make_session_factory(engine)() as session:
        principal, _ = repo.ensure_defaults(session)
        if settings.token:
            old = repo.find_token_by_hash(session, hash_token(settings.token))
            if old is not None:
                repo.revoke_token(session, old)
        repo.create_token(session, principal.id, hash_token(new_token), label="cli")
        session.commit()
    engine.dispose()
    settings.token = new_token
    write_config(settings)
    return new_token
