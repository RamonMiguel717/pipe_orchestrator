"""Diagnóstico de ambiente (B06/B14) — usado pela CLI (`pipeorc doctor`) e pelo servidor (`/info`).

Só biblioteca padrão; o SDK do Docker (Sprint 1) é opcional.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SYNC_FOLDER_MARKERS = ("onedrive", "dropbox", "google drive", "googledrive", "icloud", "box sync")


@dataclass
class Check:
    name: str
    status: str  # ok | warn | error
    message: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class DockerStatus:
    status: str  # ready | not_running | not_installed | unknown
    message: str
    data: dict[str, Any] = field(default_factory=dict)


def docker_status() -> DockerStatus:
    info: dict[str, Any] = {"os": platform.system(), "cli_on_path": shutil.which("docker")}
    if platform.system() == "Windows":
        info["engine_pipe"] = os.path.exists(r"\\.\pipe\docker_engine")
        try:
            r = subprocess.run(["wsl", "--status"], capture_output=True, timeout=10)
            info["wsl"] = r.returncode == 0
        except Exception:
            info["wsl"] = False
        info["desktop_installed"] = any(
            os.path.exists(p)
            for p in (
                r"C:\Program Files\Docker\Docker\Docker Desktop.exe",
                os.path.expandvars(r"%LOCALAPPDATA%\Docker\Docker Desktop.exe"),
            )
        )
        engine_reachable = bool(info["engine_pipe"])
    else:
        info["engine_socket"] = os.path.exists("/var/run/docker.sock")
        engine_reachable = bool(info["engine_socket"])

    try:
        import docker  # SDK opcional (Sprint 1)

        try:
            client = docker.from_env(timeout=5)
            client.ping()
            v = client.version()
            info["server_version"] = v.get("Version")
            return DockerStatus(
                "ready", f"Docker disponível (servidor {v.get('Version')}, {v.get('Os')}).", info
            )
        except Exception as e:  # noqa: BLE001 - qualquer falha do SDK vira diagnóstico
            info["sdk_error"] = str(e)[:200]
    except ImportError:
        info["sdk"] = "ausente"
        if engine_reachable and info.get("cli_on_path"):
            return DockerStatus(
                "ready", "Docker parece disponível (CLI e engine detectados; SDK chega na Sprint 1).", info
            )

    if platform.system() == "Windows":
        if not info.get("cli_on_path") and not info.get("desktop_installed"):
            extra = (
                " O WSL2 está presente, que é o pré-requisito do Docker Desktop."
                if info.get("wsl")
                else " O WSL2 não foi detectado; o Docker Desktop precisa dele."
            )
            return DockerStatus(
                "not_installed",
                "Docker não está instalado nesta máquina. O executor Docker ficará indisponível até "
                "instalar o "
                "Docker Desktop." + extra,
                info,
            )
        if not info.get("engine_pipe"):
            return DockerStatus(
                "not_running",
                "Docker Desktop está instalado mas não está em execução. Abra-o e tente de novo.",
                info,
            )
    else:
        if not info.get("cli_on_path"):
            return DockerStatus(
                "not_installed",
                "Docker não está instalado. Instale o Docker Engine para habilitar o executor.",
                info,
            )
        if not info.get("engine_socket"):
            return DockerStatus(
                "not_running", "O serviço do Docker não está em execução (socket ausente).", info
            )
    return DockerStatus(
        "unknown",
        f"Não foi possível falar com o Docker: {info.get('sdk_error', 'motivo desconhecido')}",
        info,
    )


def is_sync_folder(path: Path) -> bool:
    text = str(path).lower()
    return any(marker in text for marker in SYNC_FOLDER_MARKERS)


def port_in_use(host: str, port: int) -> bool:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def run_checks(home: Path, host: str, port: int) -> list[Check]:
    checks: list[Check] = []
    v = sys.version_info
    checks.append(
        Check(
            "python",
            "ok" if v >= (3, 12) else "error",
            f"Python {v.major}.{v.minor}.{v.micro} em {sys.executable}",
            {"executable": sys.executable},
        )
    )
    if home.exists():
        status = "warn" if is_sync_folder(home) else "ok"
        message = f"Diretório de dados: {home}"
        if status == "warn":
            message += (
                " — está dentro de uma pasta sincronizada (OneDrive/Dropbox); isso pode corromper o banco "
                "SQLite. Use PIPEORC_HOME para apontar outro lugar."
            )
        checks.append(Check("data_dir", status, message, {"path": str(home)}))
    else:
        checks.append(
            Check(
                "data_dir",
                "warn",
                f"Diretório de dados ainda não existe: {home}. Rode `pipeorc init`.",
                {"path": str(home)},
            )
        )
    busy = port_in_use(host, port)
    checks.append(
        Check(
            "port",
            "ok",
            f"Porta {host}:{port} {'em uso (servidor ativo?)' if busy else 'livre'}",
            {"host": host, "port": port, "in_use": busy},
        )
    )
    d = docker_status()
    checks.append(
        Check(
            "docker",
            {"ready": "ok", "not_running": "warn"}.get(d.status, "warn"),
            d.message,
            {"status": d.status, **d.data},
        )
    )
    return checks


def checks_as_dicts(checks: list[Check]) -> list[dict[str, Any]]:
    return [asdict(c) for c in checks]
