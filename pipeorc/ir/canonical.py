"""JSON canônico e hash da IR (ADR-0005): chaves ordenadas, tarefas por id, sem espaços."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pipeorc.ir.models import PipelineIR

OPTIONAL_KEYS = ("wait", "branch")


def canonical_dict(ir: PipelineIR) -> dict[str, Any]:
    d = ir.model_dump(mode="json")
    d["tasks"] = sorted(d["tasks"], key=lambda t: t["id"])
    for t in d["tasks"]:
        t["after"] = sorted(t["after"])
        # Emenda 2 do ADR-0005: campo novo vazio fica fora, e o hash das IRs antigas não muda
        for key in OPTIONAL_KEYS:
            if t.get(key) is None:
                t.pop(key, None)
    return d


def canonical_json(ir: PipelineIR) -> str:
    return json.dumps(canonical_dict(ir), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def ir_hash(ir: PipelineIR) -> str:
    return hashlib.sha256(canonical_json(ir).encode("utf-8")).hexdigest()
