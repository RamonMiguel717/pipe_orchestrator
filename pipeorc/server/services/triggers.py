"""Gatilhos: webhook de entrada e "ao concluir outra pipeline" (S4-11; DoR-13)."""

from __future__ import annotations

import logging
import secrets
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from pipeorc.server.engine.states import TERMINAL_RUN_STATES, RunState
from pipeorc.server.events.bus import EventBus
from pipeorc.server.security import hash_token
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Pipeline, PipelineVersion, Run, Trigger

log = logging.getLogger("pipeorc.triggers")

HOOK_TOKEN_PREFIX = "ph_"


def new_hook_token() -> str:
    return HOOK_TOKEN_PREFIX + secrets.token_urlsafe(32)


def start_run(
    session: Session,
    bus: EventBus,
    manager: Any,
    pipe: Pipeline,
    version: PipelineVersion,
    params: dict[str, Any],
    trigger: str,
    parent_run_id: str | None = None,
) -> Run:
    run = repo.create_run(session, pipe, version, params, trigger=trigger)
    run.parent_run_id = parent_run_id
    session.commit()
    bus.publish("run.state", run_id=run.id, pipeline_id=pipe.id, state=run.state)
    manager.submit(run.id)
    return run


def find_webhook(session: Session, pipeline_name: str, token: str) -> Trigger | None:
    trg = session.scalars(
        select(Trigger).where(Trigger.token_hash == hash_token(token), Trigger.kind == "webhook")
    ).first()
    if trg is None or not trg.enabled:
        return None
    pipe = session.get(Pipeline, trg.pipeline_id)
    return trg if pipe is not None and pipe.name == pipeline_name else None


def cycle_path(session: Session, upstream_id: str, target_id: str) -> list[str] | None:
    """Se ligar `upstream → target` fecha um ciclo, devolve o caminho em nomes (A → B → A)."""
    if upstream_id == target_id:
        name = session.get(Pipeline, target_id)
        return [name.name if name else target_id] * 2
    edges: dict[str, list[str]] = {}
    for trg in session.scalars(select(Trigger).where(Trigger.kind == "after_pipeline")).all():
        if trg.upstream_pipeline_id:
            edges.setdefault(trg.upstream_pipeline_id, []).append(trg.pipeline_id)
    # caminho target → … → upstream nas ligações existentes
    stack: list[list[str]] = [[target_id]]
    seen = {target_id}
    while stack:
        path = stack.pop()
        for nxt in edges.get(path[-1], []):
            if nxt == upstream_id:
                ids = [upstream_id, *path, upstream_id]
                names = []
                for pid in ids:
                    pipe = session.get(Pipeline, pid)
                    names.append(pipe.name if pipe else pid)
                return names
            if nxt not in seen:
                seen.add(nxt)
                stack.append([*path, nxt])
    return None


class TriggerService:
    """Dispara as pipelines encadeadas quando um run termina (gancho de fim de run do engine)."""

    def __init__(self, session_factory: sessionmaker[Session], bus: EventBus, manager: Any):
        self.session_factory = session_factory
        self.bus = bus
        self.manager = manager

    async def on_run_end(self, run_id: str) -> None:
        with self.session_factory() as s:
            run = repo.get_run(s, run_id)
            if run is None or run.state not in TERMINAL_RUN_STATES:
                return
            triggers = s.scalars(
                select(Trigger).where(
                    Trigger.kind == "after_pipeline",
                    Trigger.upstream_pipeline_id == run.pipeline_id,
                    Trigger.enabled.is_(True),
                )
            ).all()
            for trg in triggers:
                if trg.on == "success" and run.state != RunState.SUCCESS:
                    continue
                pipe = s.get(Pipeline, trg.pipeline_id)
                version = repo.latest_version(pipe) if pipe is not None else None
                if pipe is None or version is None:
                    continue
                new = start_run(
                    s, self.bus, self.manager, pipe, version, {}, "pipeline", parent_run_id=run.id
                )
                log.info("run %s de %s disparado pelo fim do run %s", new.id, pipe.name, run.id)
