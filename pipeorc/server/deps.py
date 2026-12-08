"""Dependências do FastAPI: estado da aplicação e sessão do banco."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from fastapi import Request
from sqlalchemy.orm import Session, sessionmaker

if TYPE_CHECKING:
    from pipeorc.plugins.loader import PluginRegistry
    from pipeorc.server.alerts.service import AlertService
    from pipeorc.server.config import Settings
    from pipeorc.server.engine.manager import RunManager
    from pipeorc.server.events.bus import EventBus
    from pipeorc.server.scheduler.loop import Scheduler
    from pipeorc.server.secrets import Vault


@dataclass
class AppState:
    settings: Settings
    session_factory: sessionmaker[Session]
    bus: EventBus
    run_manager: RunManager
    scheduler: Scheduler
    vault: Vault
    # identifica este processo: a interface sabe que o servidor reiniciou quando o valor muda
    boot_id: str = ""
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    # encerra o servidor com calma (definido por quem roda o uvicorn); None = este processo não se controla
    request_shutdown: Callable[[], None] | None = None
    plugins: PluginRegistry | None = None  # carregados na partida (S4-04)
    alerts: AlertService | None = None


def get_state(request: Request) -> AppState:
    return request.app.state.pipeorc


def get_session(request: Request) -> Iterator[Session]:
    state: AppState = request.app.state.pipeorc
    session = state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
