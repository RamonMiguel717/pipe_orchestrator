"""Tags (decorators nus) e modo de construção — ADR-0003 v1.0. SÓ BIBLIOTECA PADRÃO.

Regras:
  I1 Só dados ordenam: o resultado de um passo passado como argumento cria a dependência (`inputs`).
  I2 @test é portão: todo passo chamado depois de um @test no corpo da pipeline espera por ele.
  I3 wait_for= na chamada impõe ordem sem dados.
  I4 Literais viram `params`; parâmetros da função @pipeline (com padrão) viram parâmetros da pipeline.
  I5 O mesmo passo chamado duas vezes gera ids nome, nome_2, ...
  I6 `after` redundante com os dados é removido (redução transitiva).
Fora do modo de construção, chamar a pipeline ou um passo executa de verdade (modo de desenvolvimento).
"""

from __future__ import annotations

import contextvars
import functools
import inspect
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pipeorc.sdk import messages as msg
from pipeorc.sdk.errors import TagError
from pipeorc.sdk.secrets import SecretRef

IR_VERSION = "0.1"
WAIT_DEFAULT_INTERVAL_S = 60  # iguais aos de pipeorc.ir.models (o SDK não importa Pydantic)
WAIT_DEFAULT_MAX_S = 3600
TAGS: tuple[str, ...] = ("step", "test", "extract", "transform", "load", "notify", "branch", "wait")
STEP_OPTIONS = frozenset({"name", "retries", "timeout", "docker", "executor", "params"})
# opções próprias de alguns tipos (DoR-2, DoR-4)
TYPE_OPTIONS: dict[str, frozenset[str]] = {
    "wait": frozenset({"interval", "max_wait"}),
    "branch": frozenset({"on_true", "on_false"}),
}
CONTAINER_OPTIONS = frozenset({"name", "retries", "timeout", "image", "command", "env", "params"})
RESERVED_CALL_KWARGS = frozenset({"wait_for"})
_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PIPELINE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")

_builder: contextvars.ContextVar[GraphBuilder | None] = contextvars.ContextVar(
    "pipeorc_builder", default=None
)


# ----------------------------------------------------------------------------- referências opacas
class _Opaque:
    """Base das referências que só têm valor na execução. Qualquer uso 'de valor' gera erro claro."""

    def _blocked(self, what: str) -> None:
        raise NotImplementedError

    def __bool__(self) -> bool:
        self._blocked("if/while/not")
        return False

    def __iter__(self):
        self._blocked("for/desempacotamento")

    def __len__(self) -> int:
        self._blocked("len()")
        return 0

    def __getitem__(self, _: Any) -> Any:
        self._blocked("indexação [ ]")

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        self._blocked(f"acesso a atributo '.{name}'")

    def __eq__(self, _: object) -> bool:
        self._blocked("comparação")
        return False

    def __add__(self, _: Any) -> Any:
        self._blocked("aritmética")

    __radd__ = __sub__ = __mul__ = __truediv__ = __floordiv__ = __mod__ = __add__
    __hash__ = object.__hash__


class StepRef(_Opaque):
    """Resultado futuro de um passo."""

    def __init__(self, node: Node):
        object.__setattr__(self, "node", node)

    def __repr__(self) -> str:
        return f"<resultado de {self.node.id}>"

    def _blocked(self, what: str) -> None:
        raise TagError(msg.OPAQUE_RESULT.format(step=self.node.id, what=what))


class ParamRef(_Opaque):
    """Parâmetro da pipeline (vira ${param:nome} na IR)."""

    def __init__(self, name: str, default: Any):
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "default", default)

    def __repr__(self) -> str:
        return f"<parâmetro {self.name}>"

    def _blocked(self, what: str) -> None:
        raise TagError(msg.OPAQUE_PARAM.format(param=self.name, what=what))


# ----------------------------------------------------------------------------- grafo
@dataclass
class Node:
    id: str
    type: str
    fn: Callable[..., Any] | None
    inputs: dict[str, str] = field(default_factory=dict)
    after: list[str] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)
    options: dict[str, Any] = field(default_factory=dict)


class GraphBuilder:
    def __init__(self, name: str):
        self.name = name
        self.nodes: dict[str, Node] = {}
        self.counts: dict[str, int] = {}
        self.gates: list[str] = []

    def _unique_id(self, base: str) -> str:
        n = self.counts.get(base, 0) + 1
        self.counts[base] = n
        return base if n == 1 else f"{base}_{n}"

    def ancestors(self, nid: str) -> set[str]:
        seen: set[str] = set()
        stack = [nid]
        while stack:
            cur = self.nodes[stack.pop()]
            for dep in set(cur.inputs.values()) | set(cur.after):
                if dep not in seen:
                    seen.add(dep)
                    stack.append(dep)
        return seen

    def add(self, tag: str, fn: Callable[..., Any], args: tuple, kwargs: dict, options: dict) -> StepRef:
        label = options.get("name") or fn.__name__

        wait_for = kwargs.pop("wait_for", None)
        explicit_after: list[str] = []
        if wait_for is not None:
            refs = wait_for if isinstance(wait_for, (list, tuple)) else [wait_for]
            for r in refs:
                if not isinstance(r, StepRef):
                    raise TagError(msg.WAIT_FOR_TYPE.format(step=label, got=type(r).__name__))
                explicit_after.append(r.node.id)

        try:
            bound = inspect.signature(fn).bind_partial(*args, **kwargs)
        except TypeError as e:
            raise TagError(msg.SIGNATURE_MISMATCH.format(step=label, detail=e)) from None

        inputs: dict[str, str] = {}
        params: dict[str, Any] = {}
        for pname, val in bound.arguments.items():
            if isinstance(val, StepRef):
                inputs[pname] = val.node.id
            elif isinstance(val, ParamRef):
                params[pname] = f"${{param:{val.name}}}"
            else:
                try:
                    json.dumps(val)
                except TypeError:
                    raise TagError(
                        msg.NOT_SERIALIZABLE.format(step=label, param=pname, got=type(val).__name__)
                    ) from None
                params[pname] = val

        nid = self._unique_id(label)
        node = Node(nid, tag, fn, inputs, [], params, options)
        self.nodes[nid] = node

        upstream = set(inputs.values())
        implied: set[str] = set(upstream)
        for u in upstream:
            implied |= self.ancestors(u)
        candidates = list(dict.fromkeys(self.gates + explicit_after))
        after = [c for c in candidates if c not in implied]
        node.after = [c for c in after if not any(c in self.ancestors(o) for o in after if o != c)]

        if tag == "test":
            self.gates.append(nid)
        return StepRef(node)


def _dev_values(args: tuple, kwargs: dict) -> tuple[tuple, dict]:
    """Modo de desenvolvimento: `secret("X")` vira o valor da variável de ambiente."""

    def conv(v: Any) -> Any:
        return v.dev_value() if isinstance(v, SecretRef) else v

    return tuple(conv(a) for a in args), {k: conv(v) for k, v in kwargs.items()}


# ----------------------------------------------------------------------------- tags
def _validate_common_options(tag: str, label: str, options: dict) -> None:
    if "name" in options and not (isinstance(options["name"], str) and _NAME_RE.match(options["name"])):
        raise TagError(msg.STEP_NAME_INVALID.format(step=label))
    if "retries" in options and not (isinstance(options["retries"], int) and options["retries"] >= 0):
        raise TagError(msg.RETRIES_INVALID.format(step=label))
    if "timeout" in options and not (isinstance(options["timeout"], int) and options["timeout"] >= 1):
        raise TagError(msg.TIMEOUT_INVALID.format(step=label))
    if "params" in options:
        try:
            assert isinstance(options["params"], dict)
            json.dumps(options["params"])
        except (AssertionError, TypeError):
            raise TagError(msg.PARAMS_INVALID.format(step=label)) from None


def _branch_names(value: Any) -> list[str] | None:
    items = [value] if isinstance(value, str) else value
    if not isinstance(items, (list, tuple)) or not all(
        isinstance(i, str) and _NAME_RE.match(i) for i in items
    ):
        return None
    return list(items)


def _validate_type_options(tag: str, label: str, options: dict) -> None:
    if tag == "wait":
        for key in ("interval", "max_wait"):
            if key in options and not (isinstance(options[key], int) and options[key] >= 1):
                raise TagError(msg.WAIT_OPTION_INVALID.format(step=label, option=key))
        interval = options.get("interval", WAIT_DEFAULT_INTERVAL_S)
        if options.get("max_wait", WAIT_DEFAULT_MAX_S) < interval:
            raise TagError(msg.WAIT_MAX_LT_INTERVAL.format(step=label))
    if tag == "branch":
        for key in ("on_true", "on_false"):
            if key in options and _branch_names(options[key]) is None:
                raise TagError(msg.BRANCH_OPTION_INVALID.format(step=label, option=key))


def type_config(tag: str, options: dict) -> dict[str, Any]:
    """Campos `wait`/`branch` da IR; só aparecem quando a tag recebeu as opções (Emenda 2 do ADR-0005)."""
    if tag == "wait" and ({"interval", "max_wait"} & set(options)):
        return {
            "wait": {
                "interval_s": int(options.get("interval", WAIT_DEFAULT_INTERVAL_S)),
                "max_wait_s": int(options.get("max_wait", WAIT_DEFAULT_MAX_S)),
            }
        }
    if tag == "branch" and ({"on_true", "on_false"} & set(options)):
        return {
            "branch": {
                "on_true": _branch_names(options.get("on_true", [])) or [],
                "on_false": _branch_names(options.get("on_false", [])) or [],
            }
        }
    return {}


def executor_from_options(options: dict, label: str) -> dict[str, Any]:
    if "executor" in options and "docker" in options:
        raise TagError(msg.DOCKER_AND_EXECUTOR.format(step=label))
    if "docker" in options:
        img = options["docker"]
        if not isinstance(img, str) or not img:
            raise TagError(msg.DOCKER_IMAGE.format(step=label))
        return {"kind": "docker", "image": img, "env": {}}
    ex = options.get("executor")
    if ex is None or ex == "local":
        return {"kind": "local"}
    if isinstance(ex, dict) and ex.get("kind") == "local":
        return {"kind": "local"}
    if isinstance(ex, dict) and ex.get("kind") == "docker":
        if not ex.get("image"):
            raise TagError(msg.EXECUTOR_NO_IMAGE.format(step=label))
        return {"kind": "docker", "image": ex["image"], "env": dict(ex.get("env") or {})}
    raise TagError(msg.EXECUTOR_INVALID.format(step=label, got=ex))


def make_tag(tag: str) -> Callable[..., Any]:
    """Cria a tag de um tipo de ação; usado pelos tipos de plugin (`prefixo.nome`, DoR-8)."""
    return _make_tag(tag)


def _make_tag(tag: str) -> Callable[..., Any]:
    def decorator(fn: Callable[..., Any] | None = None, /, **options: Any) -> Any:
        accepted = STEP_OPTIONS | TYPE_OPTIONS.get(tag, frozenset())
        unknown = set(options) - accepted
        if unknown:
            raise TagError(
                msg.UNKNOWN_OPTION.format(tag=tag, unknown=sorted(unknown), accepted=sorted(accepted))
            )

        def wrap(f: Callable[..., Any]) -> Callable[..., Any]:
            label = options.get("name") or f.__name__
            _validate_common_options(tag, label, options)
            _validate_type_options(tag, label, options)
            executor_from_options(options, label)  # valida cedo
            reserved = RESERVED_CALL_KWARGS & set(inspect.signature(f).parameters)
            if reserved:
                raise TagError(msg.RESERVED_PARAM.format(tag=tag, fn=f.__name__, param=sorted(reserved)[0]))

            @functools.wraps(f)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                b = _builder.get()
                if b is None:
                    kwargs.pop("wait_for", None)
                    args, kwargs = _dev_values(args, kwargs)
                    return f(*args, **kwargs)
                return b.add(tag, f, args, kwargs, options)

            wrapper.__pipeorc_tag__ = tag  # type: ignore[attr-defined]
            wrapper.__pipeorc_options__ = dict(options)  # type: ignore[attr-defined]
            wrapper.__pipeorc_fn__ = f  # type: ignore[attr-defined]
            return wrapper

        return wrap(fn) if fn is not None else wrap

    decorator.__name__ = tag
    decorator.__qualname__ = tag
    decorator.__doc__ = f"Marca uma função como passo do tipo '{tag}'."
    return decorator


step = _make_tag("step")
test = _make_tag("test")
extract = _make_tag("extract")
transform = _make_tag("transform")
load = _make_tag("load")
notify = _make_tag("notify")
branch = _make_tag("branch")
wait = _make_tag("wait")


def container(fn: Callable[..., Any] | None = None, /, **options: Any) -> Any:
    """Passo que roda imagem + comando, sem código Python (tipo `container`, executor Docker)."""
    unknown = set(options) - CONTAINER_OPTIONS
    if unknown:
        raise TagError(
            msg.UNKNOWN_OPTION.format(
                tag="container", unknown=sorted(unknown), accepted=sorted(CONTAINER_OPTIONS)
            )
        )

    def wrap(f: Callable[..., Any]) -> Callable[..., Any]:
        label = options.get("name") or f.__name__
        if not options.get("image") or not options.get("command"):
            raise TagError(msg.CONTAINER_NEEDS.format(fn=f.__name__))
        _validate_common_options("container", label, options)
        opts = {
            "name": options.get("name"),
            "retries": options.get("retries", 0),
            "timeout": options.get("timeout"),
            "executor": {"kind": "docker", "image": options["image"], "env": dict(options.get("env") or {})},
            "params": {"command": options["command"], **dict(options.get("params") or {})},
        }
        opts = {k: v for k, v in opts.items() if v is not None}

        @functools.wraps(f)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            b = _builder.get()
            if b is None:
                kwargs.pop("wait_for", None)
                args, kwargs = _dev_values(args, kwargs)
                return f(*args, **kwargs)
            return b.add("container", f, args, kwargs, opts)

        wrapper.__pipeorc_tag__ = "container"  # type: ignore[attr-defined]
        wrapper.__pipeorc_options__ = opts  # type: ignore[attr-defined]
        wrapper.__pipeorc_fn__ = f  # type: ignore[attr-defined]
        return wrapper

    return wrap(fn) if fn is not None else wrap


# ----------------------------------------------------------------------------- pipeline
_pipelines: list[Callable[..., Any]] = []


def pipeline(
    fn: Callable[..., Any] | None = None,
    /,
    *,
    name: str | None = None,
    schedule: str | None = None,
    description: str = "",
) -> Any:
    """Marca a função que descreve o fluxo. Chamá-la fora do registro executa tudo em processo."""

    def wrap(f: Callable[..., Any]) -> Callable[..., Any]:
        pname = name or f.__name__
        if not _PIPELINE_NAME_RE.match(pname):
            raise TagError(msg.PIPELINE_NAME_INVALID.format(name=pname))
        f.__pipeorc_pipeline__ = {  # type: ignore[attr-defined]
            "name": pname,
            "schedule": schedule,
            "description": description or (inspect.getdoc(f) or ""),
        }
        _pipelines.append(f)
        return f

    return wrap(fn) if fn is not None else wrap


def registered_pipelines() -> list[Callable[..., Any]]:
    return list(_pipelines)


def reset_registry() -> None:
    _pipelines.clear()


# ----------------------------------------------------------------------------- construção → IR (dict)
def build_dict(
    pipeline_fn: Callable[..., Any], *, module_name: str = "", module_path: str = ""
) -> dict[str, Any]:
    """Executa a pipeline em modo de construção e devolve a IR como dicionário (sem Pydantic)."""
    meta = getattr(pipeline_fn, "__pipeorc_pipeline__", None)
    if meta is None:
        raise TagError(msg.NO_PIPELINE_TAG.format(fn=getattr(pipeline_fn, "__name__", repr(pipeline_fn))))

    sig = inspect.signature(pipeline_fn)
    missing = [p.name for p in sig.parameters.values() if p.default is inspect.Parameter.empty]
    if missing:
        raise TagError(msg.PIPELINE_PARAM_NO_DEFAULT.format(pipeline=meta["name"], params=missing))
    pipeline_params = {p.name: p.default for p in sig.parameters.values()}
    for k, v in pipeline_params.items():
        try:
            json.dumps(v)
        except TypeError:
            raise TagError(
                msg.NOT_SERIALIZABLE.format(step=meta["name"], param=k, got=type(v).__name__)
            ) from None

    b = GraphBuilder(meta["name"])
    token = _builder.set(b)
    try:
        pipeline_fn(**{k: ParamRef(k, v) for k, v in pipeline_params.items()})
    finally:
        _builder.reset(token)
    if not b.nodes:
        raise TagError(msg.PIPELINE_EMPTY.format(pipeline=meta["name"]))

    tasks = []
    for nid in sorted(b.nodes):
        n = b.nodes[nid]
        label = f"{meta['name']}.{nid}"
        task: dict[str, Any] = {
            "id": nid,
            "type": n.type,
            "inputs": dict(n.inputs),
            "after": list(n.after),
            "retries": int(n.options.get("retries", 0)),
            "timeout_s": n.options.get("timeout"),
            "executor": executor_from_options(n.options, label),
            "params": {**n.params, **dict(n.options.get("params") or {})},
            **type_config(n.type, n.options),
        }
        if n.type == "container":
            task["code"] = None
        else:
            task["code"] = {
                "kind": "module",
                "language": "python",
                "module": module_name,
                "callable": n.fn.__name__ if n.fn else nid,
                "path": module_path,
            }
        tasks.append(task)

    return {
        "ir_version": IR_VERSION,
        "pipeline": {
            "name": meta["name"],
            "description": meta["description"],
            "version": None,
            "schedule": {"cron": meta["schedule"]} if meta["schedule"] else None,
            "params": pipeline_params,
            "source": {"kind": "tags", "module": module_name, "path": module_path},
        },
        "tasks": tasks,
    }
