"""Código das funções de uma pipeline vinda de tags, para mostrar em modo leitura (Sprint 3, S3-10).

Lê o arquivo `.py` registrado e recorta a função de cada tarefa com `ast`, sem importar nem executar
o módulo. Mostra o arquivo como está agora: se ele mudou depois do registro, o texto pode diferir da
versão registrada (a interface avisa).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from pipeorc.i18n import t
from pipeorc.ir.models import InlineCode, ModuleCode, PipelineIR

MAX_SOURCE_BYTES = 2 * 1024 * 1024


@dataclass
class TaskSource:
    task_id: str
    source: str | None = None
    path: str | None = None
    line: int | None = None
    error: str | None = None


def _functions(tree: ast.Module) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    found: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name not in found:
            found[node.name] = node
    return found


def task_sources(ir: PipelineIR) -> list[TaskSource]:
    """Uma entrada por tarefa, na ordem da IR: o código da função ou o motivo de não haver."""
    cache: dict[str, tuple[str, dict[str, ast.FunctionDef | ast.AsyncFunctionDef]] | str] = {}
    out: list[TaskSource] = []
    for task in ir.tasks:
        code = task.code
        if isinstance(code, InlineCode):
            out.append(TaskSource(task.id, source=code.source, line=1))
            continue
        if not isinstance(code, ModuleCode):
            out.append(TaskSource(task.id, error=t("api.code.container")))
            continue
        if code.path not in cache:
            path = Path(code.path)
            try:
                if not path.is_file():
                    cache[code.path] = t("api.code.missing", path=code.path)
                elif path.stat().st_size > MAX_SOURCE_BYTES:
                    cache[code.path] = t("api.code.too_big", path=code.path)
                else:
                    text = path.read_text(encoding="utf-8")
                    cache[code.path] = (text, _functions(ast.parse(text, filename=code.path)))
            except (OSError, UnicodeDecodeError, SyntaxError, ValueError) as e:
                cache[code.path] = t("api.code.unreadable", path=code.path, reason=str(e))
        entry = cache[code.path]
        if isinstance(entry, str):
            out.append(TaskSource(task.id, path=code.path, error=entry))
            continue
        text, functions = entry
        fn = functions.get(code.callable)
        if fn is None:
            out.append(
                TaskSource(task.id, path=code.path, error=t("api.code.no_function", name=code.callable))
            )
            continue
        start = min([fn.lineno, *(d.lineno for d in fn.decorator_list)])
        end = fn.end_lineno or fn.lineno
        lines = text.splitlines()[start - 1 : end]
        out.append(TaskSource(task.id, source="\n".join(lines) + "\n", path=code.path, line=start))
    return out
