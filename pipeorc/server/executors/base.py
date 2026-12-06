"""Contrato dos executores (ADR-0009 / arquitetura §11)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol


class OnLog(Protocol):
    """Recebe uma linha do passo. `ts` (hora local, sem fuso) é quando a linha foi escrita, se o executor
    souber; sem ele, vale a hora em que a linha chegou."""

    def __call__(self, line: str, ts: datetime | None = None) -> Awaitable[None]: ...


OnEvent = Callable[..., None]  # (tipo, **dados) -> evento no bus, ex.: pull.progress


@dataclass
class AttemptContext:
    run_id: str
    task_id: str
    attempt: int
    workdir: Path
    run_dir: Path
    project_dir: Path | None
    timeout_s: int | None
    env: dict[str, str] = field(default_factory=dict)
    executor_spec: dict[str, Any] = field(default_factory=dict)
    task_type: str = "step"
    on_event: OnEvent | None = None

    @property
    def attempt_key(self) -> str:
        return f"{self.run_id}/{self.task_id}/{self.attempt}"


@dataclass
class AttemptResult:
    exit_code: int
    timed_out: bool = False
    error: str | None = None  # motivo legível quando o executor sabe mais que o código de saída

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and self.error is None


@dataclass
class ExecutorHealth:
    kind: str
    status: str  # ready | not_running | not_installed | unknown
    message: str
    data: dict[str, Any] = field(default_factory=dict)


class Executor(Protocol):
    kind: str

    async def run(self, ctx: AttemptContext, on_log: OnLog) -> AttemptResult: ...

    async def cancel(self, attempt_key: str) -> None: ...

    async def health(self) -> ExecutorHealth: ...
