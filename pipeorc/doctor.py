"""Diagnóstico de ambiente (B06/B14) — usado pela CLI (`pipeorc doctor`) e pelo servidor (`/info`).

Só biblioteca padrão no topo; o SDK do Docker (dependência do produto desde a Sprint 1) é importado na hora.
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

PING_TIMEOUT_S = 20
# diagnóstico (doctor, /info sem executor Docker): espera menos que o executor, que precisa acordar o
# Docker Desktop em economia de recursos antes de um run
DIAG_PING_TIMEOUT_S = 10
# rótulos dos contêineres do produto (S1-09); a instalação é identificada pela pasta de dados
LABEL_MANAGED = "pipeorc.managed"
LABEL_HOME = "pipeorc.home"
LABEL_RUN = "pipeorc.run"
LABEL_TASK = "pipeorc.task"
LABEL_ATTEMPT = "pipeorc.attempt"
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


def docker_status(*, ping: bool = True, sdk_error: str | None = None) -> DockerStatus:
    """Estado do Docker para o diagnóstico.

    `ping=False` só classifica (instalado, em execução), sem falar com o motor: usado por quem já tentou
    e falhou, que passa o erro em `sdk_error` (evita esperar o tempo limite duas vezes).
    """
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
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"),
            )
        )
        engine_reachable = bool(info["engine_pipe"])
    else:
        info["engine_socket"] = os.path.exists("/var/run/docker.sock")
        engine_reachable = bool(info["engine_socket"])

    if sdk_error is not None:
        info["sdk_error"] = sdk_error[:200]
    try:
        import docker

        if ping:
            try:
                client = docker.from_env(timeout=DIAG_PING_TIMEOUT_S)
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
                "unknown",
                "Docker parece disponível, mas o pacote Python 'docker' não está instalado. "
                "Reinstale o pipeorc para corrigir.",
                info,
            )

    if "timed out" in str(info.get("sdk_error", "")).lower():
        # o motor aceitou a conexão e não respondeu: Docker Desktop iniciando, acordando ou travado
        from pipeorc.i18n import t

        return DockerStatus("not_running", t("docker.no_response"), info)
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


def home_label(home: Path) -> str:
    """Identifica a instalação dona do contêiner: várias pastas de dados podem dividir o mesmo Docker."""
    import hashlib

    return hashlib.sha1(str(home.resolve()).encode("utf-8")).hexdigest()[:12]


@dataclass
class ProductContainer:
    id: str
    name: str
    status: str
    run_id: str
    task_id: str


def product_containers(home: Path) -> list[ProductContainer]:
    """Contêineres desta instalação, em qualquer estado. Exige Docker pronto."""
    import docker

    client = docker.from_env(timeout=PING_TIMEOUT_S)
    found = client.containers.list(
        all=True, filters={"label": [f"{LABEL_MANAGED}=1", f"{LABEL_HOME}={home_label(home)}"]}
    )
    return [
        ProductContainer(
            str(c.id), str(c.name), str(c.status), c.labels.get(LABEL_RUN, ""), c.labels.get(LABEL_TASK, "")
        )
        for c in found
    ]


def orphan_containers(home: Path, server_alive: bool) -> list[ProductContainer]:
    """Sem run ativo: os que já terminaram (ex.: mantidos para depuração) e, com o servidor parado, todos."""
    return [c for c in product_containers(home) if not server_alive or c.status != "running"]


def remove_containers(ids: list[str]) -> int:
    import docker

    client = docker.from_env(timeout=PING_TIMEOUT_S)
    removed = 0
    for cid in ids:
        try:
            client.containers.get(cid).remove(force=True)
            removed += 1
        except Exception:  # noqa: BLE001 - já removido
            pass
    return removed


def is_sync_folder(path: Path) -> bool:
    text = str(path).lower()
    return any(marker in text for marker in SYNC_FOLDER_MARKERS)


def port_in_use(host: str, port: int) -> bool:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def _docker_desktop_settings(settings_dir: Path | None = None) -> dict[str, Any]:
    """Só as chaves que importam (motor WSL2 e pastas compartilhadas), em minúsculas.

    O Docker Desktop grava em `settings-store.json` (versões novas) ou `settings.json` só o que difere do
    padrão; nenhum outro valor do arquivo é lido.
    """
    import json

    base = settings_dir or Path(os.environ.get("APPDATA", "")) / "Docker"
    for name in ("settings-store.json", "settings.json"):
        path = base / name
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(raw, dict):
            wanted = ("wslengineenabled", "filesharingdirectories")
            return {k.lower(): v for k, v in raw.items() if k.lower() in wanted}
    return {}


def _covered(path: Path, shared: list[str]) -> bool:
    target = os.path.normcase(os.path.normpath(str(path)))
    for item in shared:
        root = os.path.normcase(os.path.normpath(str(item)))
        if target == root or target.startswith(root.rstrip("\\/") + os.sep):
            return True
    return False


def docker_file_sharing(
    paths: list[Path], *, wsl_available: bool, settings_dir: Path | None = None
) -> Check | None:
    """D-22: sem WSL2, o Docker Desktop só monta pastas da lista *File sharing* (senão pergunta a cada run).

    Devolve None quando não se aplica (fora do Windows ou com o motor WSL2, que enxerga tudo).
    """
    from pipeorc.i18n import t

    if platform.system() != "Windows":
        return None
    settings = _docker_desktop_settings(settings_dir)
    wsl_engine = settings.get("wslengineenabled")
    if wsl_engine is None:
        wsl_engine = wsl_available  # padrão do Docker Desktop: WSL2 quando existe
    if wsl_engine:
        return None
    shared = [str(x) for x in settings.get("filesharingdirectories") or []]
    unique: list[Path] = []
    for p in paths:
        if all(os.path.normcase(str(p)) != os.path.normcase(str(u)) for u in unique):
            unique.append(p)
    missing = [p for p in unique if not _covered(p, shared)]
    data = {"shared": shared, "missing": [str(p) for p in missing]}
    if not missing:
        return Check("docker_sharing", "ok", t("docker.sharing_ok"), data)
    return Check(
        "docker_sharing", "warn", t("docker.sharing_missing", paths=", ".join(str(p) for p in missing)), data
    )


def run_checks(
    home: Path, host: str, port: int, project_dirs: list[Path] | None = None, plugins: Any = None
) -> list[Check]:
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
    if d.status == "ready" or d.data.get("desktop_installed"):
        sharing = docker_file_sharing([home, *(project_dirs or [])], wsl_available=bool(d.data.get("wsl")))
        if sharing is not None:
            checks.append(sharing)
    checks.extend(plugin_checks(plugins))
    return checks


GROUP_LABELS = {
    "action_types": "tipo de ação",
    "executors": "executor",
    "connectors": "conector",
    "alerts": "canal de alerta",
}


def plugin_checks(registry: Any = None) -> list[Check]:
    """Uma linha por plugin instalado (S4-04); plugin recusado ou com erro vira aviso com o motivo."""
    if registry is None:
        from pipeorc.plugins.loader import load_plugins  # só aqui: o topo do doctor é biblioteca padrão

        registry = load_plugins()
    if not registry.infos:
        return [Check("plugins", "ok", "Plugins: nenhum instalado", {"count": 0})]
    rows: list[Check] = []
    for info in registry.infos:
        label = (
            f"Plugin {info.name} ({GROUP_LABELS.get(info.group, info.group)}, {info.package} {info.version})"
        )
        if info.state == "ok":
            rows.append(Check(f"plugin:{info.name}", "ok", f"{label}: carregado", info.to_dict()))
        else:
            rows.append(
                Check(f"plugin:{info.name}", "warn", f"{label}: {info.state}. {info.message}", info.to_dict())
            )
    return rows


def checks_as_dicts(checks: list[Check]) -> list[dict[str, Any]]:
    return [asdict(c) for c in checks]


def report_rows(
    checks: list[Check],
    *,
    base_url: str,
    server_version: str | None,
    has_token: bool,
    orphans: list[ProductContainer] | None,
    cli_hint: bool = True,
) -> list[dict[str, Any]]:
    """Linhas do diagnóstico completo, iguais na CLI (`pipeorc doctor`) e na interface.

    `orphans=None` quando não dá para listar contêineres (Docker fora do ar): a linha não aparece.
    `cli_hint=False` tira a dica do comando de limpeza (a interface tem um botão para isso).
    """
    from pipeorc.i18n import t

    alive = server_version is not None
    rows = checks_as_dicts(checks)
    rows.append(
        {
            "name": "server",
            "status": "ok" if alive else "warn",
            "message": t("cli.doctor.server_up", url=base_url, version=server_version)
            if alive
            else t("cli.doctor.server_down", url=base_url),
            "data": {"alive": alive},
        }
    )
    rows.append(
        {
            "name": "token",
            "status": "ok" if has_token else "warn",
            "message": t("cli.doctor.token_ok") if has_token else t("cli.doctor.token_missing"),
            "data": {},
        }
    )
    if orphans is not None:
        found = f"{t('docker.orphans_found', count=len(orphans))} {', '.join(c.name for c in orphans)}."
        if cli_hint:
            found += f" {t('docker.orphans_hint')}"
        rows.append(
            {
                "name": "containers",
                "status": "warn" if orphans else "ok",
                "message": found if orphans else t("docker.orphans_none"),
                "data": {"orphans": [asdict(c) for c in orphans]},
            }
        )
    return rows


def docker_ready(checks: list[Check]) -> bool:
    return any(c.name == "docker" and c.data.get("status") == "ready" for c in checks)
