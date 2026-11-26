"""Bus de eventos em memória: id incremental, replay recente e fan-out para assinantes assíncronos."""

from __future__ import annotations

import asyncio
import json
from collections import deque
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Event:
    id: int
    kind: str  # run.state | task.state | attempt.state | log | pull.progress ...
    payload: dict[str, Any] = field(default_factory=dict)

    def to_sse(self) -> str:
        data = json.dumps({"id": self.id, "kind": self.kind, **self.payload}, ensure_ascii=False)
        return f"id: {self.id}\nevent: {self.kind}\ndata: {data}\n\n"


Filter = Callable[[Event], bool]


class EventBus:
    def __init__(self, history: int = 2000):
        self._next_id = 1
        self._history: deque[Event] = deque(maxlen=history)
        self._subscribers: dict[int, tuple[asyncio.Queue[Event | None], Filter]] = {}
        self._sub_seq = 0
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def publish(self, kind: str, **payload: Any) -> Event:
        """Pode ser chamado de qualquer thread; a entrega aos assinantes acontece no loop do servidor."""
        ev = Event(self._next_id, kind, payload)
        self._next_id += 1
        self._history.append(ev)
        loop = self._loop
        if loop is None:
            self._deliver(ev)
        else:
            try:
                running = asyncio.get_running_loop()
            except RuntimeError:
                running = None
            if running is loop:
                self._deliver(ev)
            else:
                loop.call_soon_threadsafe(self._deliver, ev)
        return ev

    def _deliver(self, ev: Event) -> None:
        for queue, flt in list(self._subscribers.values()):
            if flt(ev):
                queue.put_nowait(ev)

    def replay_since(self, last_id: int, flt: Filter) -> list[Event]:
        return [e for e in self._history if e.id > last_id and flt(e)]

    async def subscribe(self, flt: Filter, last_id: int | None = None) -> AsyncIterator[Event]:
        queue: asyncio.Queue[Event | None] = asyncio.Queue()
        self._sub_seq += 1
        key = self._sub_seq
        self._subscribers[key] = (queue, flt)
        try:
            if last_id is not None:
                for e in self.replay_since(last_id, flt):
                    yield e
            while True:
                ev = await queue.get()
                if ev is None:
                    return
                yield ev
        finally:
            self._subscribers.pop(key, None)

    def close(self) -> None:
        for queue, _ in self._subscribers.values():
            queue.put_nowait(None)
