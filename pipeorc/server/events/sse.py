"""Resposta Server-Sent Events com heartbeat."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi.responses import StreamingResponse

from pipeorc.server.events.bus import Event

HEARTBEAT_SECONDS = 15.0


async def _with_heartbeat(events: AsyncIterator[Event | str]) -> AsyncIterator[bytes]:
    it = events.__aiter__()
    pending: asyncio.Task[Event | str] | None = None
    try:
        while True:
            if pending is None:
                pending = asyncio.ensure_future(it.__anext__())
            done, _ = await asyncio.wait({pending}, timeout=HEARTBEAT_SECONDS)
            if not done:
                yield b": ping\n\n"
                continue
            try:
                item = pending.result()
            except StopAsyncIteration:
                return
            pending = None
            yield (item.to_sse() if isinstance(item, Event) else item).encode("utf-8")
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
            try:
                await pending
            except BaseException:  # noqa: BLE001 - cancelamento/fim do gerador
                pass
        aclose = getattr(it, "aclose", None)
        if aclose is not None:
            try:
                await aclose()
            except RuntimeError:
                pass


def sse_response(events: AsyncIterator[Event | str]) -> StreamingResponse:
    return StreamingResponse(
        _with_heartbeat(events),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


def sse_message(event: str, data: str, event_id: int | None = None) -> str:
    head = f"id: {event_id}\n" if event_id is not None else ""
    body = "\n".join(f"data: {line}" for line in data.splitlines() or [""])
    return f"{head}event: {event}\n{body}\n\n"
