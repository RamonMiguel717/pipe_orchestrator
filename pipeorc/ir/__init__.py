"""Definição de pipeline (IR) — ADR-0005. Fonte de verdade: os modelos Pydantic."""

from pipeorc.ir.canonical import canonical_dict, canonical_json, ir_hash
from pipeorc.ir.models import (
    ACTION_TYPES,
    IR_VERSION,
    ActionType,
    BranchConfig,
    CodeRef,
    DockerExecutor,
    ExecutorSpec,
    InlineCode,
    LocalExecutor,
    ModuleCode,
    PipelineIR,
    PipelineMeta,
    PluginExecutor,
    Schedule,
    Source,
    Task,
    WaitConfig,
)
from pipeorc.ir.yaml_io import from_yaml, to_yaml

__all__ = [
    "ACTION_TYPES",
    "IR_VERSION",
    "ActionType",
    "BranchConfig",
    "CodeRef",
    "DockerExecutor",
    "ExecutorSpec",
    "InlineCode",
    "LocalExecutor",
    "ModuleCode",
    "PipelineIR",
    "PipelineMeta",
    "PluginExecutor",
    "Schedule",
    "Source",
    "Task",
    "WaitConfig",
    "canonical_dict",
    "canonical_json",
    "from_yaml",
    "ir_hash",
    "to_yaml",
]
