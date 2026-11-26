"""YAML como formato de import/export para humanos (ADR-0005). JSON continua canônico."""

from __future__ import annotations

import yaml

from pipeorc.ir.canonical import canonical_dict
from pipeorc.ir.models import PipelineIR


def to_yaml(ir: PipelineIR) -> str:
    return yaml.safe_dump(canonical_dict(ir), sort_keys=False, allow_unicode=True, default_flow_style=False)


def from_yaml(text: str) -> PipelineIR:
    data = yaml.safe_load(text)
    return PipelineIR.model_validate(data)
