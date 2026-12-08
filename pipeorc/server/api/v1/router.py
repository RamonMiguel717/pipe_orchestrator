"""Agrega os routers da v1. Tudo exceto /health exige token."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from pipeorc.server.api.v1 import (
    alerts,
    events,
    health,
    ir,
    metrics,
    pipelines,
    runs,
    schedules,
    secrets,
    system,
    tokens,
    triggers,
)
from pipeorc.server.security import require_token

public = APIRouter()
public.include_router(health.public_router)
public.include_router(triggers.public_router)  # webhook: o token do caminho é a credencial

protected = APIRouter(dependencies=[Depends(require_token)])
protected.include_router(health.router)
protected.include_router(pipelines.router)
protected.include_router(runs.router)
protected.include_router(events.router)
protected.include_router(ir.router)
protected.include_router(schedules.router)
protected.include_router(secrets.router)
protected.include_router(tokens.router)
protected.include_router(system.router)
protected.include_router(alerts.router)
protected.include_router(triggers.router)
protected.include_router(metrics.router)
