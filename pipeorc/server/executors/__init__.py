"""Executores (ADR-0009): rodam UMA tentativa fora do processo do servidor."""

from pipeorc.server.executors.base import AttemptContext, AttemptResult, Executor, ExecutorHealth
from pipeorc.server.executors.docker import DockerExecutor
from pipeorc.server.executors.local import LocalExecutor

__all__ = ["AttemptContext", "AttemptResult", "DockerExecutor", "Executor", "ExecutorHealth", "LocalExecutor"]
