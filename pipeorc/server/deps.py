"""Dependências do FastAPI: estado da aplicação e sessão do banco."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from fastapi import Request
from sqlalchemy.orm import Session, sessionmaker

if TYPE_CHECKING:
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
