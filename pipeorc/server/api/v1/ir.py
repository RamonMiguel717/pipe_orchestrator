from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from pipeorc.ir import PipelineIR

router = APIRouter(tags=["ir"])


@router.get("/ir/schema")
async def ir_schema() -> dict[str, Any]:
    return PipelineIR.json_schema()
