"""Manutenção do servidor pedida pela interface: reiniciar, ou atualizar o pipeorc e reiniciar.

Roda como processo SEPARADO (`python -m pipeorc.maintenance <ação> ...`), criado pelo próprio servidor logo
antes de ele se encerrar: quem está de saída não consegue se religar. Só biblioteca padrão, e tudo importado
no topo — durante a atualização o `pip` troca arquivos do ambiente, e uma importação tardia poderia pegar um
pacote pela metade.

Arquivos na pasta de dados:
  maintenance.json   estado da última operação (lido por GET /api/v1/system)
  maintenance.log    os passos, com horário, e a saída dos comandos (pip, npm)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pipeorc.i18n import t

ACTIONS = ("restart", "update")
STOP_WAIT_S = 30.0
START_WAIT_S = 40.0
STEP_TIMEOUT_S = 15 * 60
LOG_TAIL_BYTES = 20_000


def state_path(home: Path) -> Path:
    return home / "maintenance.json"


def log_path(home: Path) -> Path:
    return home / "maintenance.log"


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ------------------------------------------------------------------ estado (lido pelo servidor)
def _load(home: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(state_path(home).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def write_state(home: Path, *, replace: bool = False, **fields: Any) -> dict[str, Any]:
    """Grava (ou atualiza) o estado; a troca do arquivo é atômica para o servidor nunca ler pela metade."""
    data = {} if replace else (_load(home) or {})
    data.update(fields)
    tmp = state_path(home).with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, state_path(home))
    return data


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return False
        try:
            return kernel32.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT: ainda rodando
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def process_started_at(pid: int) -> float | None:
    """Quando o processo foi criado (segundos desde 1970); None quando não dá para saber.

    Serve para conferir se um PID guardado em arquivo ainda é do processo que o gravou: o sistema reaproveita
    números, e um processo criado depois do arquivo é outro programa."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
            refs = [ctypes.byref(x) for x in (created, exited, kernel, user)]
            if not kernel32.GetProcessTimes(handle, *refs):
                return None
            ticks = (created.dwHighDateTime << 32) | created.dwLowDateTime  # 100 ns desde 1601
            return ticks / 10_000_000 - 11_644_473_600
        finally:
            kernel32.CloseHandle(handle)
    try:
        return os.stat(f"/proc/{pid}").st_mtime
    except OSError:
        return None


def read_state(home: Path) -> dict[str, Any] | None:
    """Estado da última operação. Uma operação "em andamento" cujo processo sumiu é mostrada como falha."""
    data = _load(home)
    if data is None:
        return None
    if data.get("state") == "running":
        helper = data.get("helper_pid")
        if isinstance(helper, int) and not pid_alive(helper):
            data["state"] = "failed"
            data["message"] = t("maintenance.interrupted")
    return data


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def read_log(home: Path, max_bytes: int = LOG_TAIL_BYTES) -> str:
    try:
        with open(log_path(home), "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            raw = f.read()
    except OSError:
        return ""
    text = ANSI.sub("", raw.decode("utf-8", errors="replace").replace("\r\n", "\n"))
    if size > max_bytes:  # começa no meio de uma linha: descarta o pedaço
        text = text.split("\n", 1)[-1]
    return text


# ------------------------------------------------------------------ o que a atualização faz
def checkout_root() -> Path | None:
    """Pasta do código-fonte quando o pipeorc roda de um checkout (instalação editável); senão, None.

    Só nesse caso existe o que atualizar por aqui; um pipeorc instalado por pipx é atualizado pelo pipx.
    """
    root = Path(__file__).resolve().parent.parent
    if (root / "pyproject.toml").is_file() and lockfile(root) is not None:
        return root
    return None


def lockfile(repo: Path) -> Path | None:
    for name in ("requirements-dev.lock", "requirements.lock"):
        if (repo / name).is_file():
            return repo / name
    return None


def find_npm() -> str | None:
    """`npm` do PATH ou, no Windows, das pastas padrão do Node (o servidor pode ter sido ligado antes de o
    Node entrar no PATH)."""
    found = shutil.which("npm")
    if found:
        return found
    if sys.platform == "win32":
        for var, sub in (("LOCALAPPDATA", r"Programs\nodejs"), ("ProgramFiles", "nodejs")):
            base = os.environ.get(var)
            if base and (Path(base) / sub / "npm.cmd").is_file():
                return str(Path(base) / sub / "npm.cmd")
    return None


@dataclass
class Step:
    key: str
    argv: list[str]
    cwd: Path
    extra_path: str | None = None

    @property
    def label(self) -> str:
        return t(f"maintenance.step.{self.key}")


def update_steps(repo: Path, python: str, npm: str | None) -> list[Step]:
    pip = [python, "-m", "pip", "install", "--disable-pip-version-check", "-q"]
    steps = []
    lock = lockfile(repo)
    if lock is not None:
        steps.append(Step("deps", [*pip, "-r", lock.name], repo))
    steps.append(Step("package", [*pip, "--no-deps", "-e", "."], repo))
    web = repo / "web"
    if npm and (web / "package.json").is_file():
        node_dir = str(Path(npm).parent)
        if not (web / "node_modules").is_dir():
            steps.append(Step("ui_deps", [npm, "ci", "--no-audit", "--no-fund"], web, node_dir))
        steps.append(Step("ui_build", [npm, "run", "--silent", "build"], web, node_dir))
    return steps


# ------------------------------------------------------------------ lado do servidor: criar o processo
def spawn(
    action: str,
    *,
    home: Path,
    host: str,
    port: int,
    server_pid: int,
    boot_id: str,
    repo: Path | None = None,
) -> int:
    """Cria o processo de manutenção, solto do servidor, e devolve o PID dele."""
    if action not in ACTIONS:
        raise ValueError(action)
    home.mkdir(parents=True, exist_ok=True)
    write_state(
        home,
        replace=True,
        action=action,
        state="running",
        step="stopping",
        message="",
        notes=[],
        started_at=now_iso(),
        finished_at=None,
        boot_id=boot_id,
        helper_pid=None,
    )
    cmd = [sys.executable, "-m", "pipeorc.maintenance", action]
    cmd += ["--home", str(home), "--host", host, "--port", str(port), "--server-pid", str(server_pid)]
    if repo is not None:
        cmd += ["--repo", str(repo)]
    kwargs: dict[str, Any] = {"stdin": subprocess.DEVNULL, "close_fds": True, "cwd": str(home)}
    if sys.platform == "win32":
        # sem janela (os filhos — pip, npm — herdam o console oculto) e fora do grupo do servidor
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    with open(log_path(home), "wb") as log:  # cada operação começa um registro novo
        proc = subprocess.Popen(cmd, stdout=log, stderr=log, **kwargs)
    write_state(home, helper_pid=proc.pid)
    return proc.pid


# ------------------------------------------------------------------ lado do processo de manutenção
def say(text: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {text}", flush=True)


def port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def health_ok(base_url: str) -> bool:
    try:
        with urllib.request.urlopen(base_url + "/api/v1/health", timeout=1.5) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def wait_until(condition: Any, seconds: float, pause: float = 0.2) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(pause)
    return bool(condition())


def kill(pid: int) -> None:
    """Último recurso, quando o servidor não saiu sozinho. Sem a árvore: este processo é filho dele."""
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, check=False)
        else:
            os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def run_step(step: Step) -> int:
    # sem cores: o registro é lido na interface, onde os códigos ANSI do npm e do pip viram lixo
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1", "FORCE_COLOR": "0"}
    if step.extra_path:
        env["PATH"] = step.extra_path + os.pathsep + env.get("PATH", "")
    kwargs: dict[str, Any] = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        done = subprocess.run(
            step.argv,
            cwd=str(step.cwd),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=sys.stdout,
            stderr=subprocess.STDOUT,
            timeout=STEP_TIMEOUT_S,
            check=False,
            **kwargs,
        )
    except subprocess.TimeoutExpired:
        say(t("maintenance.step_timeout", minutes=STEP_TIMEOUT_S // 60))
        return 124
    except OSError as e:
        say(str(e))
        return 127
    return done.returncode


def start_server(home: Path, host: str, port: int) -> int:
    """O mesmo que `pipeorc server start --detach`: processo solto, saída em server.out.log, PID gravado."""
    cmd = [sys.executable, "-m", "pipeorc.server", "--home", str(home), "--host", host, "--port", str(port)]
    kwargs: dict[str, Any] = {"stdin": subprocess.DEVNULL, "close_fds": True}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    with open(home / "server.out.log", "ab") as out:
        proc = subprocess.Popen(cmd, stdout=out, stderr=out, **kwargs)
    (home / "server.pid").write_text(str(proc.pid), encoding="utf-8")
    return proc.pid


def run(action: str, home: Path, host: str, port: int, server_pid: int, repo: Path | None) -> int:
    base_url = f"http://{host}:{port}"
    say(t("maintenance.waiting_stop"))
    if not wait_until(lambda: not pid_alive(server_pid), STOP_WAIT_S):
        say(t("maintenance.forcing_stop"))
        kill(server_pid)
        wait_until(lambda: not pid_alive(server_pid), 10)
    wait_until(lambda: not port_open(host, port), 10)
    try:
        (home / "server.pid").unlink()
    except OSError:
        pass

    failed: Step | None = None
    notes: list[str] = []
    if action == "update" and repo is not None:
        npm = find_npm()
        if npm is None and (repo / "web" / "package.json").is_file():
            notes.append(t("maintenance.no_node"))
            say(notes[-1])
        for step in update_steps(repo, sys.executable, npm):
            write_state(home, step=step.key)
            say(step.label)
            code = run_step(step)
            if code != 0:
                say(t("maintenance.step_failed", code=code))
                failed = step
                break

    write_state(home, step="starting", notes=notes)
    say(t("maintenance.starting"))
    start_server(home, host, port)
    back = wait_until(lambda: health_ok(base_url), START_WAIT_S, pause=0.3)
    if not back:
        message = t("maintenance.not_back", home=home)
    elif failed is not None:
        message = t("maintenance.update_failed", step=failed.label)
    else:
        message = t(f"maintenance.done.{action}")
    say(message)
    write_state(
        home,
        state="done" if back and failed is None else "failed",
        step="",
        message=message,
        finished_at=now_iso(),
    )
    return 0 if back and failed is None else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeorc.maintenance")
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--server-pid", type=int, required=True)
    parser.add_argument("--repo", type=Path, default=None)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
    try:
        return run(args.action, args.home, args.host, args.port, args.server_pid, args.repo)
    except Exception as e:  # noqa: BLE001 - o estado precisa registrar qualquer falha
        say(f"{type(e).__name__}: {e}")
        write_state(
            args.home, state="failed", step="", message=t("maintenance.crashed"), finished_at=now_iso()
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
