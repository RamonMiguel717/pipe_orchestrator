"""Agendamentos (S2-01): CRUD, habilitar/desabilitar, prévia dos próximos disparos."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from pipeorc.i18n import t
from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import ScheduleCreate, ScheduleOut, SchedulePatch, SchedulePreview
from pipeorc.server.deps import get_session
from pipeorc.server.scheduler import cron
from pipeorc.server.services import schedules as service
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Schedule, utcnow

router = APIRouter(tags=["agendamentos"])


def schedule_out(sch: Schedule) -> ScheduleOut:
    upcoming: list[str] = []
    if sch.enabled:
        try:
            upcoming = [repo.iso(d) or "" for d in cron.upcoming(sch.cron, sch.timezone, utcnow(), 3)]
        except cron.ScheduleError:
            upcoming = []
    return ScheduleOut(
        id=sch.id,
        pipeline_id=sch.pipeline_id,
        pipeline_name=sch.pipeline.name,
        cron=sch.cron,
        timezone=sch.timezone,
        enabled=sch.enabled,
        source=sch.source,
        missed_policy=sch.missed_policy,
        overlap_policy=sch.overlap_policy,
        max_catchup=sch.max_catchup,
        next_fire_at=repo.iso(sch.next_fire_at),
        last_fire_at=repo.iso(sch.last_fire_at),
        last_skipped_at=repo.iso(sch.last_skipped_at),
        skipped_count=sch.skipped_count,
        upcoming=upcoming,
        created_at=repo.iso(sch.created_at),
        updated_at=repo.iso(sch.updated_at),
    )


def _get(session: Session, schedule_id: str) -> Schedule:
    sch = repo.get_schedule(session, schedule_id)
    if sch is None:
        raise ApiError(404, "not_found", t("api.not_found.schedule", schedule_id=schedule_id))
    return sch


def _invalid(e: cron.ScheduleError) -> ApiError:
    return ApiError(422, "validation_error", str(e))


@router.get("/schedules", response_model=list[ScheduleOut])
def list_schedules(pipeline: str | None = None, session: Session = Depends(get_session)) -> list[ScheduleOut]:
    project = repo.default_project(session)
    pipeline_id = None
    if pipeline:
        pipe = repo.get_pipeline(session, project.id, pipeline)
        if pipe is None:
            raise ApiError(404, "not_found", t("api.not_found.pipeline", ref=pipeline))
        pipeline_id = pipe.id
    return [schedule_out(s) for s in repo.list_schedules(session, project.id, pipeline_id)]


@router.get("/schedules:preview", response_model=SchedulePreview)
def preview(
    cron_expr: str = Query(..., alias="cron"),
    timezone: str = "local",
    session: Session = Depends(get_session),
) -> SchedulePreview:
    try:
        fires = service.preview(cron_expr, timezone)
    except cron.ScheduleError as e:
        raise _invalid(e) from None
    return SchedulePreview(cron=cron_expr, timezone=timezone, upcoming=[repo.iso(f) or "" for f in fires])


@router.post("/schedules", response_model=ScheduleOut, status_code=201)
def create_schedule(body: ScheduleCreate, session: Session = Depends(get_session)) -> ScheduleOut:
    project = repo.default_project(session)
    pipe = repo.get_pipeline(session, project.id, body.pipeline)
    if pipe is None:
        raise ApiError(404, "not_found", t("api.not_found.pipeline", ref=body.pipeline))
    try:
        sch = service.create(
            session,
            pipe,
            cron_expr=body.cron,
            timezone=body.timezone,
            enabled=body.enabled,
            missed_policy=body.missed_policy,
            overlap_policy=body.overlap_policy,
            max_catchup=body.max_catchup,
        )
    except cron.ScheduleError as e:
        raise _invalid(e) from None
    session.commit()
    return schedule_out(_get(session, sch.id))


@router.get("/schedules/{schedule_id}", response_model=ScheduleOut)
def get_schedule(schedule_id: str, session: Session = Depends(get_session)) -> ScheduleOut:
    return schedule_out(_get(session, schedule_id))


@router.patch("/schedules/{schedule_id}", response_model=ScheduleOut)
def patch_schedule(
    schedule_id: str, body: SchedulePatch, session: Session = Depends(get_session)
) -> ScheduleOut:
    sch = _get(session, schedule_id)
    try:
        service.update(session, sch, body.model_dump(exclude_unset=True))
    except cron.ScheduleError as e:
        raise _invalid(e) from None
    session.commit()
    return schedule_out(_get(session, schedule_id))


@router.delete("/schedules/{schedule_id}", status_code=204)
def delete_schedule(schedule_id: str, session: Session = Depends(get_session)) -> Response:
    sch = _get(session, schedule_id)
    session.delete(sch)
    session.commit()
    return Response(status_code=204)
