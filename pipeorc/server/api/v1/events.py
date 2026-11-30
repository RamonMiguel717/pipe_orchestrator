from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Header

from pipeorc.i18n import t
from pipeorc.server.api.errors import ApiError
from pipeorc.server.deps import AppState, get_state
from pipeorc.server.events.bus import Event
from pipeorc.server.events.sse import sse_response
from pipeorc.server.storage import repo

router = APIRouter(tags=["eventos"])


@router.get("/events")
async def events(
    pipeline: str | None = None,
    run: str | None = None,
    include_logs: bool = False,
    state: AppState = Depends(get_state),
    last_event_id: str | None = Header(None, alias="Last-Event-ID"),
):
    """Fluxo global de eventos (SSE). Filtros opcionais por pipeline (nome ou id) e run; logs só com
    include_logs=true."""
    pipeline_id = pipeline
    if pipeline:
        with state.session_factory() as s:
            pipe = repo.get_pipeline(s, repo.default_project(s).id, pipeline)
            if pipe is None:
                raise ApiError(404, "not_found", t("api.not_found.pipeline", ref=pipeline))
            pipeline_id = pipe.id

    def flt(ev: Event) -> bool:
        if ev.kind == "log" and not include_logs:
            return False
        if pipeline_id and ev.payload.get("pipeline_id") != pipeline_id:
            return False
        if run and ev.payload.get("run_id") != run:
            return False
        return True

    async def gen() -> AsyncIterator[Event | str]:
        last = int(last_event_id) if last_event_id and last_event_id.isdigit() else None
        async for ev in state.bus.subscribe(flt, last_id=last):
            yield ev

    return sse_response(gen())
