"""Métricas por pipeline e Visão geral (S4-01; DoR-15)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from pipeorc.server.api.schemas import FailedRunOut, MetricsOut, OverviewOut
from pipeorc.server.api.v1.pipelines import _get
from pipeorc.server.deps import get_session
from pipeorc.server.storage import repo

router = APIRouter(tags=["métricas"])

LAST = Query(50, ge=1, le=500, description="quantos runs terminados entram no cálculo")


@router.get("/pipelines/{ref}/metrics", response_model=MetricsOut)
def pipeline_metrics(ref: str, last: int = LAST, session: Session = Depends(get_session)) -> MetricsOut:
    """Taxa de sucesso, duração p50/p95 dos runs com sucesso, runs na fila e rodando."""
    return MetricsOut(**repo.pipeline_metrics(session, _get(session, ref), last))


@router.get("/metrics", response_model=OverviewOut)
def overview(last: int = LAST, session: Session = Depends(get_session)) -> OverviewOut:
    """Todas as pipelines numa chamada (página Visão geral) e os 10 últimos runs com falha."""
    project = repo.default_project(session)
    pipelines = [
        MetricsOut(**repo.pipeline_metrics(session, p, last))
        for p in repo.list_pipelines(session, project.id)
    ]
    failures = [
        FailedRunOut(id=run.id, pipeline=name, error=run.error, finished_at=repo.iso(run.finished_at))
        for run, name in repo.recent_failures(session, project.id)
    ]
    return OverviewOut(pipelines=pipelines, recent_failures=failures)
