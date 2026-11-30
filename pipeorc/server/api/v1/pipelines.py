from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from pipeorc.i18n import t
from pipeorc.ir import PipelineIR, canonical_dict, to_yaml
from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import (
    PipelineOut,
    PipelinePatch,
    RegisterResult,
    VersionDiff,
    VersionOut,
    ir_task_summaries,
    version_out,
)
from pipeorc.server.api.v1.schedules import schedule_out
from pipeorc.server.deps import get_session
from pipeorc.server.scheduler import cron
from pipeorc.server.services import schedules as schedule_service
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Pipeline

router = APIRouter(tags=["pipelines"])


def _get(session: Session, ref: str) -> Pipeline:
    project = repo.default_project(session)
    pipe = repo.get_pipeline(session, project.id, ref)
    if pipe is None:
        raise ApiError(404, "not_found", t("api.not_found.pipeline", ref=ref))
    return pipe


def _diff(previous: PipelineIR | None, current: PipelineIR) -> VersionDiff | None:
    if previous is None:
        return None
    prev = {tk["id"]: json.dumps(tk, sort_keys=True) for tk in canonical_dict(previous)["tasks"]}
    cur = {tk["id"]: json.dumps(tk, sort_keys=True) for tk in canonical_dict(current)["tasks"]}
    return VersionDiff(
        added=sorted(set(cur) - set(prev)),
        removed=sorted(set(prev) - set(cur)),
        changed=sorted(k for k in set(cur) & set(prev) if cur[k] != prev[k]),
    )


@router.post("/pipelines:register", response_model=RegisterResult, status_code=201)
def register(ir: PipelineIR, session: Session = Depends(get_session)) -> RegisterResult:
    if ir.pipeline.schedule is not None:
        try:
            cron.validate(ir.pipeline.schedule.cron, cron.LOCAL_TZ)
        except cron.ScheduleError as e:
            raise ApiError(
                422,
                "ir_invalid",
                t("api.ir_invalid"),
                [{"field": "pipeline.schedule.cron", "message": str(e)}],
            ) from None
    project = repo.default_project(session)
    existing = repo.get_pipeline(session, project.id, ir.pipeline.name)
    previous = None
    if existing is not None:
        latest = repo.latest_version(existing)
        if latest is not None:
            previous = repo.load_ir(latest)
    pipe, version, created = repo.register_pipeline(session, project.id, ir)
    pipe = _get(session, pipe.id)
    sch = schedule_service.sync_from_definition(
        session, pipe, repo.load_ir(repo.latest_version(pipe) or version)
    )
    session.commit()
    pipe = _get(session, pipe.id)
    return RegisterResult(
        pipeline=PipelineOut.from_model(pipe),
        version=version_out(version),
        created=created,
        tasks=ir_task_summaries(ir),
        diff=_diff(previous, ir) if created else None,
        schedule=schedule_out(sch) if sch is not None else None,
    )


@router.patch("/pipelines/{ref}", response_model=PipelineOut)
def patch_pipeline(ref: str, body: PipelinePatch, session: Session = Depends(get_session)) -> PipelineOut:
    pipe = _get(session, ref)
    if body.max_parallel_runs is not None:
        pipe.max_parallel_runs = body.max_parallel_runs
    session.commit()
    return PipelineOut.from_model(_get(session, pipe.id))


@router.get("/pipelines", response_model=list[PipelineOut])
def list_pipelines(session: Session = Depends(get_session)) -> list[PipelineOut]:
    project = repo.default_project(session)
    return [PipelineOut.from_model(p) for p in repo.list_pipelines(session, project.id)]


@router.get("/pipelines/{ref}", response_model=PipelineOut)
def get_pipeline(ref: str, session: Session = Depends(get_session)) -> PipelineOut:
    return PipelineOut.from_model(_get(session, ref))


@router.delete("/pipelines/{ref}", status_code=204)
def delete_pipeline(ref: str, session: Session = Depends(get_session)) -> Response:
    repo.delete_pipeline(session, _get(session, ref))
    return Response(status_code=204)


@router.get("/pipelines/{ref}/versions", response_model=list[VersionOut])
def list_versions(ref: str, session: Session = Depends(get_session)) -> list[VersionOut]:
    return [version_out(v) for v in _get(session, ref).versions]


@router.get("/pipelines/{ref}/versions/{number}")
def get_version(ref: str, number: int, session: Session = Depends(get_session)) -> dict:
    pipe = _get(session, ref)
    v = repo.get_version(session, pipe, number)
    if v is None:
        raise ApiError(404, "not_found", t("api.not_found.version", ref=ref, number=number))
    return canonical_dict(repo.load_ir(v))


@router.get("/pipelines/{ref}/export")
def export_pipeline(
    ref: str, format: str = "yaml", version: int | None = None, session: Session = Depends(get_session)
):
    pipe = _get(session, ref)
    v = repo.get_version(session, pipe, version) if version is not None else repo.latest_version(pipe)
    if v is None:
        raise ApiError(404, "not_found", t("api.not_found.version", ref=ref, number=version))
    ir = repo.load_ir(v)
    if format == "yaml":
        return Response(content=to_yaml(ir), media_type="application/yaml")
    if format == "json":
        return canonical_dict(ir)
    raise ApiError(422, "validation_error", t("api.export_format", fmt=format))
