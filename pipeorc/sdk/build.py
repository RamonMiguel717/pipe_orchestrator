"""Constrói a IR (Pydantic) a partir de uma função @pipeline. Roda só no host (importa pydantic)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from pipeorc.ir.errors import validation_details
from pipeorc.ir.models import PipelineIR
from pipeorc.sdk.errors import TagError
from pipeorc.sdk.tags import build_dict


def build(pipeline_fn: Callable[..., Any], *, module_name: str = "", module_path: str = "") -> PipelineIR:
    data = build_dict(pipeline_fn, module_name=module_name, module_path=module_path)
    try:
        return PipelineIR.model_validate(data)
    except ValidationError as e:  # pragma: no cover - a inferência não gera IR inválida; defesa
        problems = "; ".join(f"{d['field']}: {d['message']}" for d in validation_details(e))
        raise TagError(f"pipeline '{data['pipeline']['name']}': IR inválida ({problems})") from None
