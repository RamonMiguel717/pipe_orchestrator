from __future__ import annotations

import json
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from pipeorc.i18n import t
from pipeorc.ir import PipelineIR, canonical_dict, ir_hash, to_yaml
from pipeorc.ir.inline import check_inline
from pipeorc.ir.source_view import task_sources
from pipeorc.sdk.discovery import DiscoveryError, discover_in_subprocess, python_files
from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import (
    BlockPorts,
    PipelineOut,
    PipelinePatch,
    PortOut,
    RegisteredFile,
    RegisterFileIn,
    RegisterFileResult,
    RegisterResult,
    TaskSourceOut,
    ValidateResult,
    VersionCodeOut,
    VersionDiff,
    VersionDiffOut,
    VersionOut,
    ir_task_summaries,
    version_out,
)
from pipeorc.server.api.v1.schedules import schedule_out
from pipeorc.server.deps import AppState, get_session, get_state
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


def _check_schedule(ir: PipelineIR) -> None:
    if ir.pipeline.schedule is None:
        return
    try:
        cron.validate(ir.pipeline.schedule.cron, cron.LOCAL_TZ)
    except cron.ScheduleError as e:
        raise ApiError(
            422,
            "ir_invalid",
            t("api.ir_invalid"),
            [{"field": "pipeline.schedule.cron", "message": str(e)}],
        ) from None


def _check_plugins(ir: PipelineIR, state: AppState | None) -> None:
    """Tipo ou executor de plugin que não está instalado neste servidor é recusado (DoR-8)."""
    plugins = state.plugins if state is not None else None
    types = plugins.action_types if plugins is not None else {}
    executors = state.run_manager.executors if state is not None else {}
    for tk in ir.tasks:
        if tk.is_plugin_type and tk.type not in types:
            raise ApiError(422, "type_not_installed", t("api.type_not_installed", type=tk.type, task=tk.id))
        if "." in tk.executor.kind and tk.executor.kind not in executors:
            raise ApiError(
                422,
                "executor_not_installed",
                t("api.executor_not_installed", kind=tk.executor.kind, task=tk.id),
            )


def _check_definition(
    session: Session, ir: PipelineIR, state: AppState | None = None
) -> tuple[Pipeline | None, list[BlockPorts]]:
    """Validações além do modelo da IR: cron, código dos blocos (S3-07, S3-11), origem (DoR-7), plugins."""
    _check_schedule(ir)
    _check_plugins(ir, state)
    blocks, problems = check_inline(ir)
    if problems:
        raise ApiError(422, "ir_invalid", t("api.ir_invalid"), problems)
    project = repo.default_project(session)
    existing = repo.get_pipeline(session, project.id, ir.pipeline.name)
    if existing is not None and existing.source_kind != ir.pipeline.source.kind:
        raise ApiError(
            409,
            "pipeline_origin_conflict",
            t(f"api.pipeline.origin_conflict.{existing.source_kind}", name=ir.pipeline.name),
        )
    ports = [
        BlockPorts(
            task_id=b.task_id, ports=[PortOut(name=p.name, has_default=p.has_default) for p in b.ports]
        )
        for b, task in zip(blocks, ir.tasks, strict=True)
        if task.code is not None and task.code.kind == "inline"
    ]
    return existing, ports


def _register(session: Session, ir: PipelineIR, state: AppState | None = None) -> RegisterResult:
    existing, _ = _check_definition(session, ir, state)
    project = repo.default_project(session)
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


@router.post("/pipelines:register", response_model=RegisterResult, status_code=201)
def register(
    ir: PipelineIR, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> RegisterResult:
    return _register(session, ir, state)


@router.post("/pipelines:validate", response_model=ValidateResult)
def validate(
    ir: PipelineIR, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> ValidateResult:
    """Valida uma IR sem salvar (S3-07): as mesmas regras do registro, com erros no formato único.

    Responde com as portas de entrada de cada bloco de código inline e com o que mudaria em relação à
    versão atual da pipeline de mesmo nome, se houver.
    """
    existing, ports = _check_definition(session, ir, state)
    latest = repo.latest_version(existing) if existing is not None else None
    previous = repo.load_ir(latest) if latest is not None else None
    return ValidateResult(
        message=t("api.validate.ok"),
        blocks=ports,
        current_version=latest.number if latest is not None else None,
        would_change=latest is None or latest.ir_hash != ir_hash(ir),
        diff=_diff(previous, ir),
    )


DISCOVERY_TIMEOUT_S = 120.0


@router.post("/pipelines:register-file", response_model=RegisterFileResult, status_code=201)
def register_file(
    body: RegisterFileIn,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> RegisterFileResult:
    """Registra as pipelines de um arquivo `.py` (ou de uma pasta) **desta máquina**, como `pipeorc register`.

    O arquivo é importado em subprocesso, com o interpretador do executor Local; nada é registrado se algum
    arquivo falhar. Aspas em volta do caminho (como no "Copiar como caminho" do Windows) são ignoradas.
    """
    raw = body.path.strip().strip("\"'").strip()
    path = Path(raw).expanduser()
    if not raw or not path.is_absolute():
        raise ApiError(422, "path_not_absolute", t("api.register_file.relative"))
    path = path.resolve()
    if not path.exists():
        raise ApiError(422, "file_not_found", t("api.register_file.missing", path=path))
    if path.is_file() and path.suffix.lower() != ".py":
        raise ApiError(422, "not_python", t("api.register_file.not_python", path=path))
    files = python_files(path)
    if not files:
        raise ApiError(422, "no_pipelines", t("api.register_file.empty_dir", path=path))
    session.commit()  # a importação pode levar segundos: nada de transação aberta no banco enquanto isso

    found: list[tuple[Path, list[str], list[PipelineIR]]] = []
    for file in files:
        try:
            result = discover_in_subprocess(file, state.settings.local_python, DISCOVERY_TIMEOUT_S)
        except DiscoveryError as e:
            raise ApiError(
                422,
                f"discovery_{e.kind}",
                t(f"api.register_file.{e.kind}", path=file),
                [{"field": str(file), "message": e.detail}],
            ) from None
        irs = [PipelineIR.model_validate(p) for p in result["pipelines"]]
        for ir in irs:
            _check_schedule(ir)
        found.append((file, list(result["warnings"]), irs))
    if not any(irs for _, _, irs in found):
        raise ApiError(422, "no_pipelines", t("api.register_file.none", path=path))
    return RegisterFileResult(
        files=[
            RegisteredFile(
                path=str(file), warnings=warnings, pipelines=[_register(session, ir, state) for ir in irs]
            )
            for file, warnings, irs in found
        ]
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
def delete_pipeline(
    ref: str, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> Response:
    """Apaga a pipeline, as versões, os agendamentos, os runs e as pastas dos runs.

    Recusa com 409 enquanto houver run da pipeline na fila ou em execução. O código da
    pipeline, no disco do usuário, não é tocado.
    """
    pipe = _get(session, ref)
    active = repo.count_active_runs(session, pipe.id)
    if active:
        raise ApiError(409, "pipeline_busy", t("api.pipeline.delete_busy", name=pipe.name, count=active))
    run_ids = repo.delete_pipeline(session, pipe)
    session.commit()
    for run_id in run_ids:
        shutil.rmtree(state.settings.runs_dir / run_id, ignore_errors=True)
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


def _version_ir(session: Session, pipe: Pipeline, ref: str, number: int) -> PipelineIR:
    v = repo.get_version(session, pipe, number)
    if v is None:
        raise ApiError(404, "not_found", t("api.not_found.version", ref=ref, number=number))
    return repo.load_ir(v)


@router.get("/pipelines/{ref}/versions/{number}/code", response_model=VersionCodeOut)
def get_version_code(ref: str, number: int, session: Session = Depends(get_session)) -> VersionCodeOut:
    """Código de cada tarefa: o inline da IR ou a função recortada do arquivo .py (sem executar)."""
    ir = _version_ir(session, _get(session, ref), ref, number)
    return VersionCodeOut(tasks=[TaskSourceOut(**vars(s)) for s in task_sources(ir)])


@router.get("/pipelines/{ref}/diff", response_model=VersionDiffOut)
def diff_versions(
    ref: str,
    from_version: int = Query(alias="from"),
    to_version: int = Query(alias="to"),
    session: Session = Depends(get_session),
) -> VersionDiffOut:
    """Blocos adicionados, removidos e alterados de `from` para `to` (S3-08)."""
    pipe = _get(session, ref)
    before = _version_ir(session, pipe, ref, from_version)
    after = _version_ir(session, pipe, ref, to_version)
    diff = _diff(before, after)
    assert diff is not None
    return VersionDiffOut(from_version=from_version, to_version=to_version, diff=diff)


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
