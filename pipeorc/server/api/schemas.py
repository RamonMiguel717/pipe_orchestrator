"""Contratos de resposta/requisição da API v1."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from pipeorc.ir import PipelineIR
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Attempt, Pipeline, PipelineVersion, Run, TaskRun


class VersionOut(BaseModel):
    number: int
    ir_hash: str
    created_at: str | None
    task_count: int


class PipelineOut(BaseModel):
    id: str
    name: str
    description: str
    source_kind: str
    created_at: str | None
    updated_at: str | None
    latest_version: int | None
    schedule: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_model(cls, p: Pipeline) -> PipelineOut:
        latest = repo.latest_version(p)
        schedule = None
        params: dict[str, Any] = {}
        if latest is not None:
            ir = repo.load_ir(latest)
            schedule = ir.pipeline.schedule.cron if ir.pipeline.schedule else None
            params = ir.pipeline.params
        return cls(
            id=p.id,
            name=p.name,
            description=p.description,
            source_kind=p.source_kind,
            created_at=repo.iso(p.created_at),
            updated_at=repo.iso(p.updated_at),
            latest_version=latest.number if latest else None,
            schedule=schedule,
            params=params,
        )


def version_out(v: PipelineVersion) -> VersionOut:
    ir = repo.load_ir(v)
    return VersionOut(
        number=v.number, ir_hash=v.ir_hash, created_at=repo.iso(v.created_at), task_count=len(ir.tasks)
    )


class TaskSummary(BaseModel):
    id: str
    type: str
    inputs: dict[str, str]
    after: list[str]
    executor: str
    params: dict[str, Any]


class VersionDiff(BaseModel):
    added: list[str]
    removed: list[str]
    changed: list[str]


class RegisterResult(BaseModel):
    pipeline: PipelineOut
    version: VersionOut
    created: bool
    tasks: list[TaskSummary]
    diff: VersionDiff | None = None


class RunCreate(BaseModel):
    pipeline: str = Field(description="id ou nome da pipeline")
    version: int | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    trigger: Literal["manual", "api"] = Field(
        "api", description="manual = disparado por uma pessoa (interface/CLI); api = integração"
    )


class AttemptOut(BaseModel):
    number: int
    state: str
    executor: str
    started_at: str | None
    finished_at: str | None
    exit_code: int | None
    error: str | None
    has_outputs: bool

    @classmethod
    def from_model(cls, a: Attempt) -> AttemptOut:
        return cls(
            number=a.number,
            state=a.state,
            executor=a.executor_kind,
            started_at=repo.iso(a.started_at),
            finished_at=repo.iso(a.finished_at),
            exit_code=a.exit_code,
            error=a.error,
            has_outputs=a.outputs_json is not None,
        )


class TaskRunOut(BaseModel):
    task_id: str
    type: str
    state: str
    current_attempt: int
    max_attempts: int
    error: str | None
    attempts: list[AttemptOut]

    @classmethod
    def from_model(cls, tr: TaskRun) -> TaskRunOut:
        return cls(
            task_id=tr.task_id,
            type=tr.task_type,
            state=tr.state,
            current_attempt=tr.current_attempt,
            max_attempts=tr.max_attempts,
            error=tr.error,
            attempts=[AttemptOut.from_model(a) for a in tr.attempts],
        )


class RunOut(BaseModel):
    id: str
    pipeline_id: str
    pipeline_name: str
    version: int
    state: str
    trigger: str
    params: dict[str, Any]
    created_at: str | None
    started_at: str | None
    finished_at: str | None
    error: str | None
    tasks: list[TaskRunOut] | None = None

    @classmethod
    def from_model(
        cls, r: Run, pipeline: Pipeline, version: PipelineVersion, with_tasks: bool = False
    ) -> RunOut:
        import json

        return cls(
            id=r.id,
            pipeline_id=r.pipeline_id,
            pipeline_name=pipeline.name,
            version=version.number,
            state=r.state,
            trigger=r.trigger,
            params=json.loads(r.params_json or "{}"),
            created_at=repo.iso(r.created_at),
            started_at=repo.iso(r.started_at),
            finished_at=repo.iso(r.finished_at),
            error=r.error,
            tasks=[TaskRunOut.from_model(tr) for tr in sorted(r.task_runs, key=lambda x: x.task_id)]
            if with_tasks
            else None,
        )


class RunPage(BaseModel):
    items: list[RunOut]
    next_cursor: str | None = None


class ExecutorInfo(BaseModel):
    kind: str
    status: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class ServerInfo(BaseModel):
    name: str = "pipeorc"
    version: str
    data_dir: str
    executors: list[ExecutorInfo]
    plugins: list[str] = Field(default_factory=list)
    ir_version: str


def ir_task_summaries(ir: PipelineIR) -> list[TaskSummary]:
    return [
        TaskSummary(
            id=t.id, type=t.type, inputs=t.inputs, after=t.after, executor=t.executor.kind, params=t.params
        )
        for t in ir.tasks
    ]
