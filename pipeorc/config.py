"""Configuração local (diretório de dados, config.toml, variáveis PIPEORC_*).

Compartilhada por servidor e CLI: a CLI precisa do endereço e do token para falar com a API,
sem importar o servidor (fronteira da arquitetura §3). Precedência: flags > env > config.toml > padrões.
"""

from __future__ import annotations

import os
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_PORT = 7421


def default_home() -> Path:
    env = os.environ.get("PIPEORC_HOME")
    if env:
        return Path(env).expanduser()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "pipeorc"
    xdg = os.environ.get("XDG_DATA_HOME")
    return (Path(xdg) if xdg else Path.home() / ".local" / "share") / "pipeorc"


@dataclass
class Settings:
    home: Path
    host: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    log_level: str = "INFO"
    token: str | None = None
    local_python: str = field(default_factory=lambda: sys.executable)
    max_parallel_runs: int = 4
    max_parallel_tasks: int = 8
    keep_failed_workdirs: bool = True
    # Sprint 2 — confiabilidade
    run_timeout_s: int | None = None
    retry_backoff_base_s: float = 1.0
    retry_backoff_max_s: float = 30.0
    # Sprint 2 — agendador e retenção
    scheduler_tick_s: float = 15.0
    retention_days: int | None = None
    retention_max_runs: int | None = None
    # Sprint 1 — executor Docker (DoR-2)
    docker_memory: str = "1g"
    docker_cpus: float = 1.0
    docker_keep_failed_containers: bool = False
    # Sprint 4 — alertas (DoR-11, DoR-12)
    public_url: str = ""  # endereço que quem recebe o alerta abre; vazio = http://host:porta
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""  # use ${secret:nome}: a senha fica no cofre
    smtp_sender: str = ""
    smtp_tls: str = "starttls"  # starttls | ssl | none
    smtp_timeout_s: float = 15.0

    @property
    def config_path(self) -> Path:
        return self.home / "config.toml"

    @property
    def secret_key_path(self) -> Path:
        return self.home / "secret.key"

    @property
    def db_path(self) -> Path:
        return self.home / "pipeorc.db"

    @property
    def db_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def runs_dir(self) -> Path:
        return self.home / "runs"

    @property
    def log_path(self) -> Path:
        return self.home / "server.log"

    @property
    def pid_path(self) -> Path:
        return self.home / "server.pid"

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def link_base_url(self) -> str:
        """Base dos links nos alertas (DoR-12)."""
        return (self.public_url or self.base_url).rstrip("/")

    def to_toml_dict(self) -> dict[str, Any]:
        return {
            "server": {
                "host": self.host,
                "port": self.port,
                "log_level": self.log_level,
                "public_url": self.public_url,
            },
            "auth": {"token": self.token or ""},
            "executor": {
                "local": {"python": self.local_python},
                "docker": {
                    "memory": self.docker_memory,
                    "cpus": self.docker_cpus,
                    "keep_failed_containers": self.docker_keep_failed_containers,
                },
            },
            "limits": {
                "max_parallel_runs": self.max_parallel_runs,
                "max_parallel_tasks": self.max_parallel_tasks,
                "keep_failed_workdirs": self.keep_failed_workdirs,
                "run_timeout_s": self.run_timeout_s or 0,
                "retry_backoff_base_s": self.retry_backoff_base_s,
                "retry_backoff_max_s": self.retry_backoff_max_s,
            },
            "scheduler": {"tick_s": self.scheduler_tick_s},
            "retention": {
                "days": self.retention_days or 0,
                "max_runs_per_pipeline": self.retention_max_runs or 0,
            },
            "alerts": {
                "smtp": {
                    "host": self.smtp_host,
                    "port": self.smtp_port,
                    "user": self.smtp_user,
                    "password": self.smtp_password,
                    "sender": self.smtp_sender,
                    "tls": self.smtp_tls,
                    "timeout_s": self.smtp_timeout_s,
                }
            },
        }


def load_settings(home: Path | None = None, **overrides: Any) -> Settings:
    home = (home or default_home()).expanduser().resolve()
    s = Settings(home=home)
    cfg_path = s.config_path
    if cfg_path.exists():
        data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
        server = data.get("server", {})
        s.host = str(server.get("host", s.host))
        s.port = int(server.get("port", s.port))
        s.log_level = str(server.get("log_level", s.log_level))
        s.public_url = str(server.get("public_url", s.public_url))
        s.token = data.get("auth", {}).get("token") or None
        s.local_python = str(data.get("executor", {}).get("local", {}).get("python", s.local_python))
        docker_cfg = data.get("executor", {}).get("docker", {})
        s.docker_memory = str(docker_cfg.get("memory", s.docker_memory))
        s.docker_cpus = float(docker_cfg.get("cpus", s.docker_cpus))
        s.docker_keep_failed_containers = bool(
            docker_cfg.get("keep_failed_containers", s.docker_keep_failed_containers)
        )
        limits = data.get("limits", {})
        s.max_parallel_runs = int(limits.get("max_parallel_runs", s.max_parallel_runs))
        s.max_parallel_tasks = int(limits.get("max_parallel_tasks", s.max_parallel_tasks))
        s.keep_failed_workdirs = bool(limits.get("keep_failed_workdirs", s.keep_failed_workdirs))
        s.run_timeout_s = int(limits.get("run_timeout_s", 0)) or None
        s.retry_backoff_base_s = float(limits.get("retry_backoff_base_s", s.retry_backoff_base_s))
        s.retry_backoff_max_s = float(limits.get("retry_backoff_max_s", s.retry_backoff_max_s))
        s.scheduler_tick_s = float(data.get("scheduler", {}).get("tick_s", s.scheduler_tick_s))
        retention = data.get("retention", {})
        s.retention_days = int(retention.get("days", 0)) or None
        s.retention_max_runs = int(retention.get("max_runs_per_pipeline", 0)) or None
        smtp = data.get("alerts", {}).get("smtp", {})
        s.smtp_host = str(smtp.get("host", s.smtp_host))
        s.smtp_port = int(smtp.get("port", s.smtp_port))
        s.smtp_user = str(smtp.get("user", s.smtp_user))
        s.smtp_password = str(smtp.get("password", s.smtp_password))
        s.smtp_sender = str(smtp.get("sender", s.smtp_sender))
        s.smtp_tls = str(smtp.get("tls", s.smtp_tls))
        s.smtp_timeout_s = float(smtp.get("timeout_s", s.smtp_timeout_s))
    if os.environ.get("PIPEORC_HOST"):
        s.host = os.environ["PIPEORC_HOST"]
    if os.environ.get("PIPEORC_PORT"):
        s.port = int(os.environ["PIPEORC_PORT"])
    if os.environ.get("PIPEORC_TOKEN"):
        s.token = os.environ["PIPEORC_TOKEN"]
    if os.environ.get("PIPEORC_LOG_LEVEL"):
        s.log_level = os.environ["PIPEORC_LOG_LEVEL"]
    for k, v in overrides.items():
        if v is not None:
            setattr(s, k, v)
    return s


def write_config(settings: Settings) -> None:
    import tomli_w

    settings.home.mkdir(parents=True, exist_ok=True)
    path = settings.config_path
    path.write_text(tomli_w.dumps(settings.to_toml_dict()), encoding="utf-8")
    _restrict_permissions(path)


def _restrict_permissions(path: Path) -> None:
    """600 em POSIX. No Windows, %LOCALAPPDATA% já é privado do usuário por ACL padrão (ADR-0008)."""
    if sys.platform != "win32":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
