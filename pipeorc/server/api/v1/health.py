from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends

import pipeorc
from pipeorc.doctor import docker_status
from pipeorc.ir import ACTION_TYPES, IR_VERSION
from pipeorc.server.api.schemas import ActionTypeOut, ExecutorInfo, PluginInfoOut, ServerInfo
from pipeorc.server.deps import AppState, get_state

public_router = APIRouter(tags=["saúde"])
router = APIRouter(tags=["saúde"])


@public_router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": pipeorc.__version__}


@router.get("/info", response_model=ServerInfo)
async def info(state: AppState = Depends(get_state)) -> ServerInfo:
    executors: list[ExecutorInfo] = []
    for kind, ex in state.run_manager.executors.items():
        try:
            h = await ex.health()
        except Exception as e:  # noqa: BLE001 - executor de plugin com defeito não derruba o /info
            executors.append(ExecutorInfo(kind=kind, status="unknown", message=f"{type(e).__name__}: {e}"))
            continue
        executors.append(ExecutorInfo(kind=h.kind, status=h.status, message=h.message, data=h.data))
    if "docker" not in state.run_manager.executors:
        d = await asyncio.to_thread(docker_status)
        executors.append(ExecutorInfo(kind="docker", status=d.status, message=d.message, data=d.data))
    return ServerInfo(
        version=pipeorc.__version__,
        data_dir=str(state.settings.home),
        executors=executors,
        ir_version=IR_VERSION,
        plugins=[PluginInfoOut(**i.to_dict()) for i in (state.plugins.infos if state.plugins else [])],
    )


@router.get("/action-types", response_model=list[ActionTypeOut])
async def action_types(state: AppState = Depends(get_state)) -> list[ActionTypeOut]:
    """Tipos de ação deste servidor: os do núcleo e os de plugin carregados (paleta do construtor)."""
    out = [ActionTypeOut(name=name) for name in ACTION_TYPES]
    if state.plugins is not None:
        owners = {i.name: i.package for i in state.plugins.infos if i.group == "action_types"}
        for name, obj in sorted(state.plugins.action_types.items()):
            out.append(
                ActionTypeOut(
                    name=name,
                    plugin=owners.get(name),
                    label=obj.label,
                    description=obj.description,
                    icon=obj.icon,
                    color=obj.color,
                    code_template=obj.code_template,
                )
            )
    return out
