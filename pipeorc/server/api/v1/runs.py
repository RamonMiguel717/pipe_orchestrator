from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from pipeorc.i18n import t
from pipeorc.ir import PipelineIR
from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import (
    CancelOut,
    PruneOut,
    PruneRequest,
    RunCreate,
    RunOut,
    RunPage,
    TaskRunOut,
)
from pipeorc.server.deps import AppState, get_session, get_state
from pipeorc.server.events.bus import Event
from pipeorc.server.events.sse import sse_message, sse_response
from pipeorc.server.services import retention
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Pipeline, PipelineVersion, Run

router = APIRouter(tags=["runs"])
TERMINAL = {"SUCCESS", "FAILED", "SKIPPED", "CANCELLED"}


def check_params(pipe: Pipeline, ir: PipelineIR, params: dict[str, Any]) -> None:
    """Parâmetros que a pipeline não declara são recusados (422, com a lista dos aceitos)."""
    unknown = sorted(set(params) - set(ir.pipeline.params))
    if unknown:
        raise ApiError(
            422,
            "validation_error",
            t(
                "api.run.unknown_params",
                pipeline=pipe.name,
                params=unknown,
                accepted=sorted(ir.pipeline.params) or "nenhum",
            ),
        )


def _run_out(session: Session, run: Run, with_tasks: bool) -> RunOut:
    pipe = session.get(repo.Pipeline, run.pipeline_id)
    version = session.get(PipelineVersion, run.pipeline_version_id)
    assert pipe is not None and version is not None
    return RunOut.from_model(run, pipe, version, with_tasks=with_tasks)


def _get_run(session: Session, run_id: str) -> Run:
    run = repo.get_run(session, run_id)
    if run is None:
        raise ApiError(404, "not_found", t("api.not_found.run", run_id=run_id))
    return run


@router.post("/runs", response_model=RunOut, status_code=202)
def create_run(
    body: RunCreate, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> RunOut:
    project = repo.default_project(session)
    pipe = repo.get_pipeline(session, project.id, body.pipeline)
    if pipe is None:
        raise ApiError(404, "not_found", t("api.not_found.pipeline", ref=body.pipeline))
    version = (
        repo.get_version(session, pipe, body.version)
        if body.version is not None
        else repo.latest_version(pipe)
    )
    if version is None:
        raise ApiError(404, "not_found", t("api.not_found.version", ref=body.pipeline, number=body.version))
    ir = repo.load_ir(version)
    check_params(pipe, ir, body.params)
    for task in ir.tasks:
        if task.executor.kind not in state.run_manager.executors:
            raise ApiError(
                409,
                "executor_unavailable",
                t("api.run.executor_unavailable", kind=task.executor.kind, reason="não configurado"),
            )
    run = repo.create_run(session, pipe, version, body.params, trigger=body.trigger)
    session.commit()
    out = _run_out(session, repo.get_run(session, run.id) or run, with_tasks=True)
    state.bus.publish("run.state", run_id=run.id, pipeline_id=pipe.id, state=run.state)
    state.run_manager.submit(run.id)
    return out


def parse_moment(value: str | None, field: str) -> datetime | None:
    """Data ou data-hora ISO. Sem fuso, vale o horário local do servidor. Devolve UTC sem fuso."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ApiError(422, "validation_error", t("api.bad_moment", field=field, value=value)) from None
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.astimezone(UTC).replace(tzinfo=None)


@router.get("/runs", response_model=RunPage)
def list_runs(
    pipeline: str | None = None,
    state: str | None = Query(None, alias="state"),
    since: str | None = Query(None, description="início do período (ISO; inclusivo)"),
    until: str | None = Query(None, description="fim do período (ISO; exclusivo)"),
    limit: int = Query(50, ge=1, le=200),
    after: str | None = None,
    session: Session = Depends(get_session),
) -> RunPage:
    project = repo.default_project(session)
    pipeline_id = None
    if pipeline:
        pipe = repo.get_pipeline(session, project.id, pipeline)
        if pipe is None:
            raise ApiError(404, "not_found", t("api.not_found.pipeline", ref=pipeline))
        pipeline_id = pipe.id
    since_dt, until_dt = parse_moment(since, "since"), parse_moment(until, "until")
    try:
        rows, next_cursor = repo.list_runs(
            session,
            project_id=project.id,
            pipeline_id=pipeline_id,
            state=state,
            since=since_dt,
            until=until_dt,
            limit=limit,
            after=after,
        )
    except ValueError:
        raise ApiError(422, "validation_error", t("api.bad_cursor")) from None
    return RunPage(items=[_run_out(session, r, with_tasks=False) for r in rows], next_cursor=next_cursor)


@router.post("/runs:prune", response_model=PruneOut)
def prune_runs(
    body: PruneRequest, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> PruneOut:
    """Remove runs terminados fora da retenção (S2-17). Sem `days` nem `keep`, usa a configuração."""
    days = body.days if body.days is not None else state.settings.retention_days
    keep = body.keep if body.keep is not None else state.settings.retention_max_runs
    if days is None and keep is None:
        raise ApiError(422, "validation_error", t("api.prune.no_rule"))
    result = retention.prune(session, state.settings, days=days, keep=keep, dry_run=body.dry_run)
    session.commit()
    return PruneOut(**result.__dict__)


@router.post("/runs/{run_id}:cancel", response_model=CancelOut, status_code=202)
async def cancel_run(
    run_id: str, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> CancelOut:
    """Cancela um run (S2-08): na fila, termina na hora; em execução, interrompe as tentativas."""
    run = _get_run(session, run_id)
    if run.state in repo.TERMINAL_RUN_STATES:
        raise ApiError(409, "run_finished", t("api.run.already_finished", run_id=run_id, state=run.state))
    result = await state.run_manager.cancel(run_id)
    if result == "not_active":
        state.run_manager.cancel_orphan_pending(run_id)
        result = "cancelled"
    session.expire_all()
    current = _get_run(session, run_id)
    return CancelOut(run_id=run_id, result=result, state=current.state)  # type: ignore[arg-type]


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, session: Session = Depends(get_session)) -> RunOut:
    return _run_out(session, _get_run(session, run_id), with_tasks=True)


@router.get("/runs/{run_id}/tasks", response_model=list[TaskRunOut])
def list_tasks(run_id: str, session: Session = Depends(get_session)) -> list[TaskRunOut]:
    run = _get_run(session, run_id)
    return [TaskRunOut.from_model(tr) for tr in sorted(run.task_runs, key=lambda x: x.task_id)]


def _attempt(session: Session, run_id: str, task_id: str, number: int):
    _get_run(session, run_id)
    tr = repo.get_task_run(session, run_id, task_id)
    if tr is None:
        raise ApiError(404, "not_found", t("api.not_found.task", task_id=task_id, run_id=run_id))
    att = repo.get_attempt(session, tr, number)
    if att is None:
        raise ApiError(404, "not_found", t("api.not_found.attempt", task_id=task_id, number=number))
    return att


@router.get("/runs/{run_id}/tasks/{task_id}/attempts/{number}/logs", response_class=PlainTextResponse)
def get_logs(
    run_id: str,
    task_id: str,
    number: int,
    tail: int | None = Query(None, ge=1),
    session: Session = Depends(get_session),
) -> str:
    att = _attempt(session, run_id, task_id, number)
    path = Path(att.log_path)
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    if tail:
        text = "\n".join(text.splitlines()[-tail:]) + ("\n" if text.endswith("\n") else "")
    return text


@router.get("/runs/{run_id}/tasks/{task_id}/attempts/{number}/logs/stream")
async def stream_logs(
    run_id: str,
    task_id: str,
    number: int,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
):
    att = _attempt(session, run_id, task_id, number)
    log_path = Path(att.log_path)
    already_done = att.state in TERMINAL

    def flt(ev: Event) -> bool:
        return (
            ev.payload.get("run_id") == run_id
            and ev.payload.get("task_id") == task_id
            and ev.payload.get("attempt") == number
        )

    async def gen() -> AsyncIterator[Event | str]:
        # 1) o que já está no arquivo
        existing = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        if existing:
            yield sse_message("log.snapshot", existing)
        if already_done:
            yield sse_message("end", att.state)
            return
        # 2) o que chegar pelo bus até a tentativa terminar
        async for ev in state.bus.subscribe(flt):
            if ev.kind == "log":
                yield ev
            elif ev.kind == "attempt.state" and ev.payload.get("state") in TERMINAL:
                yield sse_message("end", str(ev.payload.get("state")), ev.id)
                return

    return sse_response(gen())


@router.get("/runs/{run_id}/events")
async def run_events(
    run_id: str,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
    last_event_id: str | None = Header(None, alias="Last-Event-ID"),
):
    run = _get_run(session, run_id)

    def flt(ev: Event) -> bool:
        return ev.payload.get("run_id") == run_id and ev.kind != "log"

    async def gen() -> AsyncIterator[Event | str]:
        if run.state in TERMINAL:
            yield sse_message("end", run.state)
            return
        last = int(last_event_id) if last_event_id and last_event_id.isdigit() else None
        async for ev in state.bus.subscribe(flt, last_id=last):
            yield ev
            if ev.kind == "run.state" and ev.payload.get("state") in TERMINAL:
                yield sse_message("end", str(ev.payload.get("state")), ev.id)
                return

    return sse_response(gen())
