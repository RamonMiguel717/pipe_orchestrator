from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Header

from pipeorc.server.deps import AppState, get_state
from pipeorc.server.events.bus import Event
from pipeorc.server.events.sse import sse_response

router = APIRouter(tags=["eventos"])


@router.get("/events")
async def events(
    pipeline: str | None = None,
    run: str | None = None,
    include_logs: bool = False,
    state: AppState = Depends(get_state),
    last_event_id: str | None = Header(None, alias="Last-Event-ID"),
):
    """Fluxo global de eventos (SSE). Filtros opcionais por pipeline e run; logs só com include_logs=true."""

    def flt(ev: Event) -> bool:
        if ev.kind == "log" and not include_logs:
            return False
        if pipeline and ev.payload.get("pipeline_id") != pipeline:
            return False
        if run and ev.payload.get("run_id") != run:
            return False
        return True

    async def gen() -> AsyncIterator[Event | str]:
        last = int(last_event_id) if last_event_id and last_event_id.isdigit() else None
        async for ev in state.bus.subscribe(flt, last_id=last):
            yield ev

    return sse_response(gen())
