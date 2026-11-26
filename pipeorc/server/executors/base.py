"""Contrato dos executores (ADR-0009 / arquitetura §11)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

OnLog = Callable[[str], Awaitable[None]]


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

    @property
    def attempt_key(self) -> str:
        return f"{self.run_id}/{self.task_id}/{self.attempt}"


@dataclass
class AttemptResult:
    exit_code: int
    timed_out: bool = False
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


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
