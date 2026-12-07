"""Verificação do código dos blocos do construtor (`code.kind = inline`): Sprint 3, S3-07 e S3-11.

Regras (DoR-4 e DoR-6 da Sprint 3):
- até 64 KB de código por bloco e até 100 blocos numa pipeline do construtor;
- o código precisa compilar; o erro de sintaxe aponta a linha;
- o código define, no nível de cima, a função com o nome do bloco (`entrypoint`);
- cada parâmetro da função é uma porta de entrada: precisa de ligação (`inputs`), de valor nas
  propriedades (`params`) ou de valor padrão; `*args` e `**kwargs` não são aceitos;
- cada ligação e cada propriedade correspondem a um parâmetro da função.

Só biblioteca padrão: roda no servidor sem executar o código do usuário.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any

from pipeorc.i18n import t
from pipeorc.ir.models import InlineCode, PipelineIR, Task

MAX_INLINE_BYTES = 64 * 1024
MAX_BUILDER_TASKS = 100


@dataclass
class Port:
    name: str
    has_default: bool


@dataclass
class BlockCheck:
    task_id: str
    ports: list[Port] = field(default_factory=list)
    problems: list[dict[str, Any]] = field(default_factory=list)


def _problem(task_id: str, message: str, line: int | None = None) -> dict[str, Any]:
    detail: dict[str, Any] = {"field": f"tasks.{task_id}.code.source", "message": message, "task": task_id}
    if line is not None:
        detail["line"] = line
    return detail


def check_block(task: Task) -> BlockCheck:
    """Problemas e portas de um bloco com código inline (lista vazia para os outros tipos de código)."""
    result = BlockCheck(task.id)
    code = task.code
    if not isinstance(code, InlineCode):
        return result
    size = len(code.source.encode("utf-8"))
    if size > MAX_INLINE_BYTES:
        result.problems.append(
            _problem(
                task.id,
                t("ir.inline.too_big", task=task.id, kb=round(size / 1024), limit=MAX_INLINE_BYTES // 1024),
            )
        )
        return result
    try:
        tree = ast.parse(code.source, filename=f"<bloco {task.id}>")
    except SyntaxError as e:
        result.problems.append(
            _problem(
                task.id, t("ir.inline.syntax", task=task.id, line=e.lineno or 1, msg=e.msg), e.lineno or 1
            )
        )
        return result
    fn = next(
        (
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == code.entrypoint
        ),
        None,
    )
    if fn is None:
        result.problems.append(
            _problem(task.id, t("ir.inline.no_function", task=task.id, name=code.entrypoint))
        )
        return result
    args = fn.args
    if args.vararg is not None or args.kwarg is not None:
        result.problems.append(_problem(task.id, t("ir.inline.varargs", task=task.id), fn.lineno))
    positional = [*args.posonlyargs, *args.args]
    defaults_from = len(positional) - len(args.defaults)
    ports = [Port(a.arg, i >= defaults_from) for i, a in enumerate(positional)]
    ports += [Port(a.arg, d is not None) for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=True)]
    result.ports = ports
    names = {p.name for p in ports}
    for port in ports:
        if port.name not in task.inputs and port.name not in task.params and not port.has_default:
            result.problems.append(
                _problem(task.id, t("ir.inline.port_unbound", task=task.id, param=port.name), fn.lineno)
            )
    for name in sorted({*task.inputs, *task.params} - names):
        result.problems.append(
            _problem(task.id, t("ir.inline.unknown_port", task=task.id, param=name), fn.lineno)
        )
    return result


def check_inline(ir: PipelineIR) -> tuple[list[BlockCheck], list[dict[str, Any]]]:
    """Verifica todos os blocos; devolve as verificações por bloco e a lista única de problemas."""
    problems: list[dict[str, Any]] = []
    if ir.pipeline.source.kind == "builder" and len(ir.tasks) > MAX_BUILDER_TASKS:
        problems.append(
            {
                "field": "tasks",
                "message": t("ir.inline.too_many", count=len(ir.tasks), limit=MAX_BUILDER_TASKS),
            }
        )
    blocks = [check_block(task) for task in ir.tasks]
    for block in blocks:
        problems.extend(block.problems)
    return blocks, problems
