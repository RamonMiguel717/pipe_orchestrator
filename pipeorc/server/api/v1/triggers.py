"""Gatilhos por pipeline e webhook de entrada (S4-11; DoR-13)."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from pipeorc.server.api.errors import ApiError
from pipeorc.server.api.schemas import HookOut, TriggerIn, TriggerOut
from pipeorc.server.api.v1.pipelines import _get
from pipeorc.server.api.v1.runs import check_params
from pipeorc.server.deps import AppState, get_session, get_state
from pipeorc.server.security import hash_token
from pipeorc.server.services.triggers import cycle_path, find_webhook, new_hook_token, start_run
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Pipeline, Trigger

router = APIRouter(tags=["gatilhos"])
public_router = APIRouter(tags=["gatilhos"])

MAX_HOOK_BODY = 64 * 1024


def _out(session: Session, trg: Trigger, token: str | None = None) -> TriggerOut:
    upstream = session.get(Pipeline, trg.upstream_pipeline_id) if trg.upstream_pipeline_id else None
    pipe = session.get(Pipeline, trg.pipeline_id)
    path = f"/api/v1/hooks/{pipe.name if pipe else '?'}/***" if trg.kind == "webhook" else None
    return TriggerOut(
        id=trg.id,
        kind=trg.kind,
        upstream=upstream.name if upstream else None,
        on=trg.on,
        enabled=trg.enabled,
        created_at=repo.iso(trg.created_at),
        path=path,
        token=token,
    )


@router.get("/pipelines/{ref}/triggers", response_model=list[TriggerOut])
def list_triggers(ref: str, session: Session = Depends(get_session)) -> list[TriggerOut]:
    pipe = _get(session, ref)
    rows = session.scalars(
        select(Trigger).where(Trigger.pipeline_id == pipe.id).order_by(Trigger.created_at)
    ).all()
    return [_out(session, t) for t in rows]


@router.post("/pipelines/{ref}/triggers", response_model=TriggerOut, status_code=201)
def create_trigger(ref: str, body: TriggerIn, session: Session = Depends(get_session)) -> TriggerOut:
    """Webhook: o token aparece só nesta resposta. Encadeamento: ciclo é recusado (409)."""
    pipe = _get(session, ref)
    if body.kind == "webhook":
        token = new_hook_token()
        trg = Trigger(pipeline_id=pipe.id, kind="webhook", token_hash=hash_token(token), on="success")
        session.add(trg)
        session.commit()
        return _out(session, trg, token=token)
    if not body.upstream:
        raise ApiError(422, "trigger_invalid", "informe a pipeline de origem (upstream)")
    upstream = _get(session, body.upstream)
    cycle = cycle_path(session, upstream.id, pipe.id)
    if cycle is not None:
        raise ApiError(
            409,
            "trigger_cycle",
            f"esse encadeamento fecha um ciclo: {' → '.join(cycle)}. Remova uma das ligações.",
        )
    exists = session.scalars(
        select(Trigger).where(
            Trigger.pipeline_id == pipe.id,
            Trigger.kind == "after_pipeline",
            Trigger.upstream_pipeline_id == upstream.id,
        )
    ).first()
    if exists is not None:
        raise ApiError(409, "trigger_exists", f"{pipe.name} já é disparada ao concluir {upstream.name}")
    trg = Trigger(pipeline_id=pipe.id, kind="after_pipeline", upstream_pipeline_id=upstream.id, on=body.on)
    session.add(trg)
    session.commit()
    return _out(session, trg)


@router.delete("/pipelines/{ref}/triggers/{trigger_id}", status_code=204)
def delete_trigger(ref: str, trigger_id: str, session: Session = Depends(get_session)) -> Response:
    pipe = _get(session, ref)
    trg = session.get(Trigger, trigger_id)
    if trg is None or trg.pipeline_id != pipe.id:
        raise ApiError(404, "not_found", f"o gatilho '{trigger_id}' não existe nesta pipeline")
    session.delete(trg)
    session.commit()
    return Response(status_code=204)


@public_router.post("/hooks/{pipeline}/{token}", response_model=HookOut, status_code=202)
async def hook(pipeline: str, token: str, request: Request, state: AppState = Depends(get_state)) -> HookOut:
    """Webhook de entrada: o token do caminho é a credencial; o corpo JSON traz os parâmetros do run."""
    raw = await request.body()
    if len(raw) > MAX_HOOK_BODY:
        raise ApiError(413, "payload_too_large", "o corpo do webhook passa de 64 KB")
    with state.session_factory() as s:
        trg = find_webhook(s, pipeline, token)
        if trg is None:
            raise ApiError(404, "not_found", "gatilho não encontrado")
        try:
            params = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            raise ApiError(422, "validation_error", "o corpo do webhook precisa ser um objeto JSON") from None
        if not isinstance(params, dict):
            raise ApiError(422, "validation_error", "o corpo do webhook precisa ser um objeto JSON")
        pipe = s.get(Pipeline, trg.pipeline_id)
        version = repo.latest_version(pipe) if pipe is not None else None
        if pipe is None or version is None:
            raise ApiError(404, "not_found", "gatilho não encontrado")
        check_params(pipe, repo.load_ir(version), params)
        run = start_run(s, state.bus, state.run_manager, pipe, version, params, "webhook")
        return HookOut(run_id=run.id, pipeline=pipe.name)
