"""Modelos da IR v0.1 (ADR-0005). Mensagens de validação em pt-BR."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

IR_VERSION = "0.1"
ACTION_TYPES: tuple[str, ...] = (
    "step",
    "test",
    "extract",
    "transform",
    "load",
    "notify",
    "container",
    "branch",
    "wait",
)
ActionType = Literal["step", "test", "extract", "transform", "load", "notify", "container", "branch", "wait"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LocalExecutor(_Strict):
    kind: Literal["local"] = "local"


class DockerExecutor(_Strict):
    kind: Literal["docker"] = "docker"
    image: str = Field(min_length=1)
    env: dict[str, str] = Field(default_factory=dict)


ExecutorSpec = Annotated[LocalExecutor | DockerExecutor, Field(discriminator="kind")]


class ModuleCode(_Strict):
    kind: Literal["module"] = "module"
    language: Literal["python"] = "python"
    module: str
    callable: str
    path: str


class InlineCode(_Strict):
    kind: Literal["inline"] = "inline"
    language: Literal["python"] = "python"
    source: str
    entrypoint: str


CodeRef = Annotated[ModuleCode | InlineCode, Field(discriminator="kind")]


class Task(_Strict):
    id: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    type: ActionType
    inputs: dict[str, str] = Field(default_factory=dict, description="parâmetro -> id da tarefa a montante")
    after: list[str] = Field(default_factory=list, description="ordem sem dados (@test, wait_for)")
    retries: int = Field(0, ge=0)
    timeout_s: int | None = Field(None, ge=1)
    params: dict[str, Any] = Field(default_factory=dict)
    executor: ExecutorSpec = Field(default_factory=LocalExecutor)
    code: CodeRef | None = None

    @model_validator(mode="after")
    def _check_code(self) -> Task:
        if self.type == "container":
            if self.code is not None:
                raise ValueError(f"tarefa '{self.id}': tipo 'container' não leva código Python")
            if self.executor.kind != "docker":
                raise ValueError(f"tarefa '{self.id}': tipo 'container' exige executor docker com imagem")
            if not self.params.get("command"):
                raise ValueError(f"tarefa '{self.id}': tipo 'container' exige params.command")
        elif self.code is None:
            raise ValueError(f"tarefa '{self.id}': falta 'code' (module ou inline)")
        return self


class Schedule(_Strict):
    cron: str = Field(min_length=1)


class Source(_Strict):
    kind: Literal["tags", "builder"]
    module: str | None = None
    path: str | None = None


class PipelineMeta(_Strict):
    name: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    description: str = ""
    version: str | None = None
    schedule: Schedule | None = None
    params: dict[str, Any] = Field(
        default_factory=dict, description="parâmetros da pipeline com valores padrão"
    )
    source: Source


class PipelineIR(_Strict):
    ir_version: Literal["0.1"] = "0.1"
    pipeline: PipelineMeta
    tasks: list[Task] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_graph(self) -> PipelineIR:
        ids = [t.id for t in self.tasks]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"ids de tarefa duplicados: {dupes}")
        known = set(ids)
        deps: dict[str, set[str]] = {}
        for t in self.tasks:
            d = set(t.inputs.values()) | set(t.after)
            for ref in sorted(d):
                if ref not in known:
                    raise ValueError(f"tarefa '{t.id}' depende de '{ref}', que não existe")
                if ref == t.id:
                    raise ValueError(f"tarefa '{t.id}' depende dela mesma")
            deps[t.id] = d
        # ciclos (Kahn)
        indeg = {i: len(deps[i]) for i in ids}
        ready = sorted(i for i, n in indeg.items() if n == 0)
        seen = 0
        while ready:
            cur = ready.pop(0)
            seen += 1
            for i in ids:
                if cur in deps[i]:
                    indeg[i] -= 1
                    if indeg[i] == 0:
                        ready.append(i)
        if seen != len(ids):
            stuck = sorted(i for i, n in indeg.items() if n > 0)
            raise ValueError(f"ciclo de dependências envolvendo {stuck}")
        return self

    # utilidades de grafo
    def task(self, task_id: str) -> Task:
        for t in self.tasks:
            if t.id == task_id:
                return t
        raise KeyError(task_id)

    def dependencies(self, task_id: str) -> set[str]:
        t = self.task(task_id)
        return set(t.inputs.values()) | set(t.after)

    def dependents(self, task_id: str) -> set[str]:
        return {t.id for t in self.tasks if task_id in (set(t.inputs.values()) | set(t.after))}

    def topological_order(self) -> list[str]:
        order: list[str] = []
        pending = {t.id: self.dependencies(t.id) for t in self.tasks}
        while pending:
            ready = sorted(i for i, d in pending.items() if not d)
            order.extend(ready)
            for r in ready:
                pending.pop(r)
            for d in pending.values():
                d.difference_update(ready)
        return order

    @classmethod
    def json_schema(cls) -> dict[str, Any]:
        schema = cls.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        schema["$id"] = f"pipeorc/ir/{IR_VERSION}"
        return schema
