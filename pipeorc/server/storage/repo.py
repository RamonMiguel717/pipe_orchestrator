"""Repositório: operações de leitura/escrita sobre as entidades. Única camada que toca no banco."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from pipeorc.ir import PipelineIR, canonical_json, ir_hash
from pipeorc.server.storage.models import (
    ApiToken,
    Attempt,
    Pipeline,
    PipelineVersion,
    Principal,
    Project,
    Run,
    TaskRun,
    utcnow,
)

DEFAULT_PROJECT = "default"
DEFAULT_PRINCIPAL = "local"


# ---------------------------------------------------------------- bootstrap
def ensure_defaults(session: Session) -> tuple[Principal, Project]:
    principal = session.scalar(select(Principal).where(Principal.name == DEFAULT_PRINCIPAL))
    if principal is None:
        principal = Principal(name=DEFAULT_PRINCIPAL, kind="user")
        session.add(principal)
    project = session.scalar(select(Project).where(Project.name == DEFAULT_PROJECT))
    if project is None:
        project = Project(name=DEFAULT_PROJECT)
        session.add(project)
    session.flush()
    return principal, project


def default_project(session: Session) -> Project:
    project = session.scalar(select(Project).where(Project.name == DEFAULT_PROJECT))
    if project is None:
        _, project = ensure_defaults(session)
    return project


# ---------------------------------------------------------------- tokens
def create_token(session: Session, principal_id: str, token_hash: str, label: str = "") -> ApiToken:
    tok = ApiToken(principal_id=principal_id, token_hash=token_hash, label=label)
    session.add(tok)
    session.flush()
    return tok


def find_active_token(session: Session, token_hash: str) -> ApiToken | None:
    tok = session.scalar(select(ApiToken).where(ApiToken.token_hash == token_hash))
    if tok is None or tok.revoked_at is not None:
        return None
    return tok


def touch_token(session: Session, token: ApiToken) -> None:
    now = utcnow()
    if token.last_used_at is None or (now - token.last_used_at).total_seconds() > 60:
        token.last_used_at = now


# ---------------------------------------------------------------- pipelines
def list_pipelines(session: Session, project_id: str) -> list[Pipeline]:
    return list(
        session.scalars(
            select(Pipeline)
            .where(Pipeline.project_id == project_id)
            .options(selectinload(Pipeline.versions))
            .order_by(Pipeline.name)
        )
    )


def get_pipeline(session: Session, project_id: str, ref: str) -> Pipeline | None:
    stmt = select(Pipeline).where(Pipeline.project_id == project_id).options(selectinload(Pipeline.versions))
    pipe = session.scalar(stmt.where(Pipeline.id == ref))
    if pipe is None:
        pipe = session.scalar(stmt.where(Pipeline.name == ref))
    return pipe


def latest_version(pipeline: Pipeline) -> PipelineVersion | None:
    return pipeline.versions[-1] if pipeline.versions else None


def get_version(session: Session, pipeline: Pipeline, number: int) -> PipelineVersion | None:
    return session.scalar(
        select(PipelineVersion).where(
            PipelineVersion.pipeline_id == pipeline.id, PipelineVersion.number == number
        )
    )


def register_pipeline(
    session: Session, project_id: str, ir: PipelineIR
) -> tuple[Pipeline, PipelineVersion, bool]:
    """Cria a pipeline se preciso e uma nova versão se o hash for inédito; devolve (pipeline, versão, nova).

    Versões são imutáveis (ADR-0005): mesma IR, mesmo hash, mesma versão.
    """
    pipe = get_pipeline(session, project_id, ir.pipeline.name)
    if pipe is None:
        pipe = Pipeline(
            project_id=project_id,
            name=ir.pipeline.name,
            description=ir.pipeline.description,
            source_kind=ir.pipeline.source.kind,
        )
        session.add(pipe)
        session.flush()
    h = ir_hash(ir)
    for v in pipe.versions:
        if v.ir_hash == h:
            return pipe, v, False
    version = PipelineVersion(
        pipeline_id=pipe.id, number=len(pipe.versions) + 1, ir_json=canonical_json(ir), ir_hash=h
    )
    session.add(version)
    pipe.description = ir.pipeline.description
    pipe.source_kind = ir.pipeline.source.kind
    pipe.updated_at = utcnow()
    session.flush()
    session.refresh(pipe)
    return pipe, version, True


def delete_pipeline(session: Session, pipeline: Pipeline) -> None:
    runs = session.scalars(select(Run).where(Run.pipeline_id == pipeline.id)).all()
    for r in runs:
        session.delete(r)
    session.delete(pipeline)
    session.flush()


def load_ir(version: PipelineVersion) -> PipelineIR:
    return PipelineIR.model_validate_json(version.ir_json)


# ---------------------------------------------------------------- runs
def create_run(
    session: Session, pipeline: Pipeline, version: PipelineVersion, params: dict, trigger: str
) -> Run:
    ir = load_ir(version)
    run = Run(
        pipeline_id=pipeline.id,
        pipeline_version_id=version.id,
        state="PENDING",
        trigger=trigger,
        params_json=json.dumps(params, ensure_ascii=False),
    )
    session.add(run)
    session.flush()
    for task in ir.tasks:
        session.add(
            TaskRun(
                run_id=run.id,
                task_id=task.id,
                task_type=task.type,
                state="PENDING",
                max_attempts=task.retries + 1,
            )
        )
    session.flush()
    session.refresh(run)
    return run


def get_run(session: Session, run_id: str) -> Run | None:
    return session.scalar(
        select(Run)
        .where(Run.id == run_id)
        .options(selectinload(Run.task_runs).selectinload(TaskRun.attempts))
    )


def list_runs(
    session: Session,
    *,
    project_id: str,
    pipeline_id: str | None = None,
    state: str | None = None,
    limit: int = 50,
    after: str | None = None,
) -> tuple[list[Run], str | None]:
    stmt = select(Run).join(Pipeline, Pipeline.id == Run.pipeline_id).where(Pipeline.project_id == project_id)
    if pipeline_id:
        stmt = stmt.where(Run.pipeline_id == pipeline_id)
    if state:
        stmt = stmt.where(Run.state == state)
    if after:
        anchor = session.get(Run, after)
        if anchor is None:
            raise ValueError("cursor")
        stmt = stmt.where(
            (Run.created_at < anchor.created_at)
            | ((Run.created_at == anchor.created_at) & (Run.id < anchor.id))
        )
    stmt = stmt.order_by(Run.created_at.desc(), Run.id.desc()).limit(limit + 1)
    rows = list(session.scalars(stmt))
    has_more = len(rows) > limit
    rows = rows[:limit]
    next_cursor = rows[-1].id if has_more and rows else None
    return rows, next_cursor


def get_task_run(session: Session, run_id: str, task_id: str) -> TaskRun | None:
    return session.scalar(
        select(TaskRun)
        .where(TaskRun.run_id == run_id, TaskRun.task_id == task_id)
        .options(selectinload(TaskRun.attempts))
    )


def get_attempt(session: Session, task_run: TaskRun, number: int) -> Attempt | None:
    for a in task_run.attempts:
        if a.number == number:
            return a
    return None


def set_run_state(session: Session, run: Run, state: str, *, error: str | None = None) -> None:
    run.state = state
    now = utcnow()
    if state == "RUNNING" and run.started_at is None:
        run.started_at = now
    if state in ("SUCCESS", "FAILED", "CANCELLED"):
        run.finished_at = now
    if error:
        run.error = error
    session.flush()


def mark_orphan_runs_failed(session: Session, reason: str) -> int:
    runs = session.scalars(select(Run).where(Run.state.in_(["RUNNING", "PENDING"]))).all()
    for r in runs:
        r.state = "FAILED"
        r.error = reason
        r.finished_at = utcnow()
        for tr in r.task_runs:
            if tr.state in ("PENDING", "QUEUED", "RUNNING", "RETRY_WAIT"):
                tr.state = "FAILED"
                tr.error = reason
                for a in tr.attempts:
                    if a.state in ("PENDING", "QUEUED", "RUNNING"):
                        a.state = "FAILED"
                        a.error = reason
                        a.finished_at = utcnow()
    session.flush()
    return len(runs)


def iso(dt: datetime | None) -> str | None:
    return None if dt is None else dt.isoformat(timespec="milliseconds") + "Z"
