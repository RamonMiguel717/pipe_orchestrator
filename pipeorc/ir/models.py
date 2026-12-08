"""Modelos da IR v0.1 (ADR-0005). Mensagens de validação em pt-BR."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, model_validator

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
CoreActionType = Literal[
    "step", "test", "extract", "transform", "load", "notify", "container", "branch", "wait"
]
# tipo ou executor de plugin: prefixo.nome (Emenda 2 do ADR-0005)
PLUGIN_NAME_PATTERN = r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$"
PluginActionType = Annotated[str, Field(pattern=PLUGIN_NAME_PATTERN)]
ActionType = CoreActionType | PluginActionType
WAIT_DEFAULT_INTERVAL_S = 60
WAIT_DEFAULT_MAX_S = 3600


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LocalExecutor(_Strict):
    kind: Literal["local"] = "local"


class DockerExecutor(_Strict):
    kind: Literal["docker"] = "docker"
    image: str = Field(min_length=1)
    env: dict[str, str] = Field(default_factory=dict)


class PluginExecutor(_Strict):
    kind: str = Field(pattern=PLUGIN_NAME_PATTERN)
    config: dict[str, Any] = Field(default_factory=dict)


def _executor_tag(value: Any) -> str:
    kind = value.get("kind", "local") if isinstance(value, dict) else getattr(value, "kind", "local")
    return kind if kind in ("local", "docker") else "plugin"


ExecutorSpec = Annotated[
    Annotated[LocalExecutor, Tag("local")]
    | Annotated[DockerExecutor, Tag("docker")]
    | Annotated[PluginExecutor, Tag("plugin")],
    Discriminator(_executor_tag),
]


class WaitConfig(_Strict):
    """`@wait(interval=…, max_wait=…)`: verificação a cada `interval_s` até `max_wait_s` (DoR-2)."""

    interval_s: int = Field(WAIT_DEFAULT_INTERVAL_S, ge=1)
    max_wait_s: int = Field(WAIT_DEFAULT_MAX_S, ge=1)

    @model_validator(mode="after")
    def _check(self) -> WaitConfig:
        if self.max_wait_s < self.interval_s:
            raise ValueError("wait: max_wait_s precisa ser maior ou igual a interval_s")
        return self


class BranchConfig(_Strict):
    """Ramos do `@branch` quando o passo devolve um booleano (DoR-4)."""

    on_true: list[str] = Field(default_factory=list)
    on_false: list[str] = Field(default_factory=list)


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
    wait: WaitConfig | None = None
    branch: BranchConfig | None = None

    @property
    def is_plugin_type(self) -> bool:
        return "." in self.type

    @model_validator(mode="after")
    def _check_code(self) -> Task:
        if self.wait is not None and self.type != "wait":
            raise ValueError(f"tarefa '{self.id}': 'wait' só vale para o tipo wait")
        if self.branch is not None and self.type != "branch":
            raise ValueError(f"tarefa '{self.id}': 'branch' só vale para o tipo branch")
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
        for t in self.tasks:
            if t.branch is None:
                continue
            direct = {o.id for o in self.tasks if t.id in (set(o.inputs.values()) | set(o.after))}
            for ref in t.branch.on_true + t.branch.on_false:
                if ref not in direct:
                    raise ValueError(f"o ramo '{ref}' não depende de '{t.id}'")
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
