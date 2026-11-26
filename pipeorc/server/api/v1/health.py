from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends

import pipeorc
from pipeorc.doctor import docker_status
from pipeorc.ir import IR_VERSION
from pipeorc.server.api.schemas import ExecutorInfo, ServerInfo
from pipeorc.server.deps import AppState, get_state

public_router = APIRouter(tags=["saúde"])
router = APIRouter(tags=["saúde"])


@public_router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": pipeorc.__version__}


@router.get("/info", response_model=ServerInfo)
async def info(state: AppState = Depends(get_state)) -> ServerInfo:
    executors: list[ExecutorInfo] = []
    for ex in state.run_manager.executors.values():
        h = await ex.health()
        executors.append(ExecutorInfo(kind=h.kind, status=h.status, message=h.message, data=h.data))
    if "docker" not in state.run_manager.executors:
        d = await asyncio.to_thread(docker_status)
        executors.append(ExecutorInfo(kind="docker", status=d.status, message=d.message, data=d.data))
    return ServerInfo(
        version=pipeorc.__version__,
        data_dir=str(state.settings.home),
        executors=executors,
        ir_version=IR_VERSION,
    )
