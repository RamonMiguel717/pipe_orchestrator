"""Repositório: operações de leitura/escrita sobre as entidades. Única camada que toca no banco."""

from __future__ import annotations

import json
import math
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, selectinload

from pipeorc.ir import PipelineIR, canonical_json, ir_hash
from pipeorc.server.storage.models import (
    AlertDelivery,
    AlertRule,
    ApiToken,
    Attempt,
    Pipeline,
    PipelineVersion,
    Principal,
    Project,
    Run,
    Schedule,
    Secret,
    TaskRun,
    Trigger,
    utcnow,
)

TERMINAL_RUN_STATES = ("SUCCESS", "FAILED", "CANCELLED")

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


def find_token_by_hash(session: Session, token_hash: str) -> ApiToken | None:
    """Qualquer token com este hash, revogado ou não."""
    return session.scalar(select(ApiToken).where(ApiToken.token_hash == token_hash))


def list_tokens(session: Session, include_revoked: bool = False) -> list[ApiToken]:
    stmt = select(ApiToken).order_by(ApiToken.created_at)
    if not include_revoked:
        stmt = stmt.where(ApiToken.revoked_at.is_(None))
    return list(session.scalars(stmt))


def get_token(session: Session, token_id: str) -> ApiToken | None:
    return session.get(ApiToken, token_id)


def revoke_token(session: Session, token: ApiToken) -> None:
    if token.revoked_at is None:
        token.revoked_at = utcnow()
        session.flush()


# ---------------------------------------------------------------- segredos
def list_secrets(session: Session, project_id: str) -> list[Secret]:
    return list(session.scalars(select(Secret).where(Secret.project_id == project_id).order_by(Secret.name)))


def get_secret(session: Session, project_id: str, name: str) -> Secret | None:
    return session.scalar(select(Secret).where(Secret.project_id == project_id, Secret.name == name))


def upsert_secret(session: Session, project_id: str, name: str, ciphertext: str) -> tuple[Secret, bool]:
    secret = get_secret(session, project_id, name)
    if secret is None:
        secret = Secret(project_id=project_id, name=name, ciphertext=ciphertext)
        session.add(secret)
        session.flush()
        return secret, True
    secret.ciphertext = ciphertext
    secret.updated_at = utcnow()
    session.flush()
    return secret, False


def delete_secret(session: Session, secret: Secret) -> None:
    session.delete(secret)
    session.flush()


# ---------------------------------------------------------------- agendamentos
def list_schedules(session: Session, project_id: str, pipeline_id: str | None = None) -> list[Schedule]:
    stmt = (
        select(Schedule)
        .join(Pipeline, Pipeline.id == Schedule.pipeline_id)
        .where(Pipeline.project_id == project_id)
        .options(selectinload(Schedule.pipeline))
        .order_by(Pipeline.name, Schedule.created_at)
    )
    if pipeline_id:
        stmt = stmt.where(Schedule.pipeline_id == pipeline_id)
    return list(session.scalars(stmt))


def get_schedule(session: Session, schedule_id: str) -> Schedule | None:
    return session.scalar(
        select(Schedule).where(Schedule.id == schedule_id).options(selectinload(Schedule.pipeline))
    )


def due_schedules(session: Session, now: datetime) -> list[Schedule]:
    return list(
        session.scalars(
            select(Schedule)
            .where(
                Schedule.enabled.is_(True), Schedule.next_fire_at.is_not(None), Schedule.next_fire_at <= now
            )
            .options(selectinload(Schedule.pipeline))
            .order_by(Schedule.next_fire_at)
        )
    )


def definition_schedule(pipeline: Pipeline) -> Schedule | None:
    return next((s for s in pipeline.schedules if s.source == "definition"), None)


def count_active_runs(session: Session, pipeline_id: str) -> int:
    return len(
        session.scalars(
            select(Run.id).where(Run.pipeline_id == pipeline_id, Run.state.in_(["PENDING", "RUNNING"]))
        ).all()
    )


# ---------------------------------------------------------------- pipelines
def list_pipelines(session: Session, project_id: str) -> list[Pipeline]:
    return list(
        session.scalars(
            select(Pipeline)
            .where(Pipeline.project_id == project_id)
            .options(selectinload(Pipeline.versions), selectinload(Pipeline.schedules))
            .order_by(Pipeline.name)
        )
    )


def get_pipeline(session: Session, project_id: str, ref: str) -> Pipeline | None:
    stmt = (
        select(Pipeline)
        .where(Pipeline.project_id == project_id)
        .options(selectinload(Pipeline.versions), selectinload(Pipeline.schedules))
    )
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


def delete_pipeline(session: Session, pipeline: Pipeline) -> list[str]:
    """Apaga a pipeline com versões, agendamentos e runs; devolve os ids dos runs apagados.

    Run aponta para PipelineVersion sem relationship, então o SQLAlchemy não sabe que os
    runs têm de sair antes das versões: o flush intermediário garante essa ordem.
    """
    runs = session.scalars(select(Run).where(Run.pipeline_id == pipeline.id)).all()
    run_ids = [r.id for r in runs]
    # Sprint 4: regras de alerta (e seus envios) e gatilhos, inclusive os que esperam por esta pipeline
    rules = session.scalars(select(AlertRule).where(AlertRule.pipeline_id == pipeline.id)).all()
    rule_ids = [r.id for r in rules]
    if rule_ids or run_ids:
        session.execute(
            delete(AlertDelivery).where(
                or_(AlertDelivery.rule_id.in_(rule_ids), AlertDelivery.run_id.in_(run_ids))
            )
        )
    for rule in rules:
        session.delete(rule)
    session.execute(
        delete(Trigger).where(
            or_(Trigger.pipeline_id == pipeline.id, Trigger.upstream_pipeline_id == pipeline.id)
        )
    )
    for r in runs:
        session.delete(r)
    session.flush()
    session.delete(pipeline)
    session.flush()
    return run_ids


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
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 50,
    after: str | None = None,
) -> tuple[list[Run], str | None]:
    stmt = select(Run).join(Pipeline, Pipeline.id == Run.pipeline_id).where(Pipeline.project_id == project_id)
    if pipeline_id:
        stmt = stmt.where(Run.pipeline_id == pipeline_id)
    if state:
        stmt = stmt.where(Run.state == state)
    if since:
        stmt = stmt.where(Run.created_at >= since)
    if until:
        stmt = stmt.where(Run.created_at < until)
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
    """Runs que estavam RUNNING quando o servidor caiu: FAILED com motivo. Os PENDING ficam para reenvio."""
    runs = session.scalars(select(Run).where(Run.state == "RUNNING")).all()
    now = utcnow()
    for r in runs:
        r.state = "FAILED"
        r.error = reason
        r.finished_at = now
        for tr in r.task_runs:
            if tr.state in ("QUEUED", "RUNNING", "RETRY_WAIT"):
                tr.state = "FAILED"
                tr.error = reason
            elif tr.state == "PENDING":
                tr.state = "SKIPPED"
                tr.error = reason
            for a in tr.attempts:
                if a.state in ("PENDING", "QUEUED", "RUNNING"):
                    a.state = "FAILED"
                    a.error = reason
                    a.finished_at = now
    session.flush()
    return len(runs)


def pending_run_ids(session: Session) -> list[str]:
    return list(session.scalars(select(Run.id).where(Run.state == "PENDING").order_by(Run.created_at)))


def prune_candidates(
    session: Session, project_id: str, *, older_than: datetime | None, keep_per_pipeline: int | None
) -> list[Run]:
    """Runs terminados fora da retenção: mais antigos que `older_than` ou além dos N mais recentes."""
    stmt = (
        select(Run)
        .join(Pipeline, Pipeline.id == Run.pipeline_id)
        .where(Pipeline.project_id == project_id, Run.state.in_(TERMINAL_RUN_STATES))
        .order_by(Run.pipeline_id, Run.created_at.desc(), Run.id.desc())
    )
    victims: dict[str, Run] = {}
    seen_per_pipeline: dict[str, int] = {}
    for r in session.scalars(stmt):
        seen_per_pipeline[r.pipeline_id] = seen_per_pipeline.get(r.pipeline_id, 0) + 1
        if older_than is not None and r.created_at < older_than:
            victims[r.id] = r
        if keep_per_pipeline is not None and seen_per_pipeline[r.pipeline_id] > keep_per_pipeline:
            victims[r.id] = r
    return sorted(victims.values(), key=lambda r: r.created_at)


def delete_runs(session: Session, runs: list[Run]) -> None:
    for r in runs:
        session.delete(r)
    session.flush()


def iso(dt: datetime | None) -> str | None:
    return None if dt is None else dt.isoformat(timespec="milliseconds") + "Z"


# ---------------------------------------------------------------- métricas (S4-01, DoR-15)
def percentile(values: list[float], q: float) -> float | None:
    """Percentil pelo posto mais próximo: o menor valor com pelo menos q dos dados abaixo ou igual."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(q * len(ordered)))
    return ordered[rank - 1]


def pipeline_metrics(session: Session, pipeline: Pipeline, last: int) -> dict[str, Any]:
    finished = session.scalars(
        select(Run)
        .where(Run.pipeline_id == pipeline.id, Run.state.in_(TERMINAL_RUN_STATES))
        .order_by(Run.created_at.desc())
        .limit(last)
    ).all()
    counts = {st: sum(1 for r in finished if r.state == st) for st in TERMINAL_RUN_STATES}
    decided = counts["SUCCESS"] + counts["FAILED"]
    durations = [
        (r.finished_at - r.started_at).total_seconds()
        for r in finished
        if r.state == "SUCCESS" and r.started_at is not None and r.finished_at is not None
    ]
    active = session.execute(
        select(Run.state, func.count())
        .where(Run.pipeline_id == pipeline.id, Run.state.in_(("PENDING", "RUNNING")))
        .group_by(Run.state)
    ).all()
    by_state = {state: n for state, n in active}
    latest = session.scalars(
        select(Run).where(Run.pipeline_id == pipeline.id).order_by(Run.created_at.desc()).limit(1)
    ).first()
    return {
        "pipeline": pipeline.name,
        "pipeline_id": pipeline.id,
        "last": len(finished),
        "success": counts["SUCCESS"],
        "failed": counts["FAILED"],
        "cancelled": counts["CANCELLED"],
        "success_rate": counts["SUCCESS"] / decided if decided else None,
        "p50_s": percentile(durations, 0.5),
        "p95_s": percentile(durations, 0.95),
        "queued": by_state.get("PENDING", 0),
        "running": by_state.get("RUNNING", 0),
        "last_run_id": latest.id if latest else None,
        "last_run_state": latest.state if latest else None,
        "last_run_at": iso(latest.created_at) if latest else None,
    }


def recent_failures(session: Session, project_id: str, limit: int = 10) -> list[tuple[Run, str]]:
    rows = session.execute(
        select(Run, Pipeline.name)
        .join(Pipeline, Pipeline.id == Run.pipeline_id)
        .where(Pipeline.project_id == project_id, Run.state == "FAILED")
        .order_by(Run.finished_at.desc(), Run.created_at.desc())
        .limit(limit)
    ).all()
    return [(run, name) for run, name in rows]
