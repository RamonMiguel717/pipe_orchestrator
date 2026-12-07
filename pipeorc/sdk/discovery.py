"""Descoberta de pipelines em um arquivo Python.

Executa como SUBPROCESSO (`python -m pipeorc.sdk.discovery <arquivo>`): importa o módulo do usuário,
constrói a IR de cada @pipeline e imprime JSON em stdout. Nunca roda dentro do servidor (ADR-0003).

Saída (stdout): {"pipelines": [IR...], "warnings": [str...]}
Códigos de saída: 0 ok | 3 erro de tag (mensagem em stderr) | 4 erro ao importar (traceback em stderr)
Como subprocesso, stdout e stderr saem sempre em UTF-8, qualquer que seja a codificação do console.
"""

from __future__ import annotations

import ast
import builtins
import importlib.util
import json
import pathlib
import sys
import traceback
from typing import Any

from pipeorc.ir.canonical import canonical_dict
from pipeorc.sdk import messages as msg
from pipeorc.sdk import tags
from pipeorc.sdk.build import build
from pipeorc.sdk.errors import TagError


def _import_module(path: pathlib.Path) -> Any:
    tags.reset_registry()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"não foi possível carregar {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


def _untagged_call_warnings(module: Any, path: pathlib.Path) -> list[str]:
    """Chamadas, no corpo de uma @pipeline, a nomes que não são funções com tag (rodariam no registro)."""
    warnings: list[str] = []
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return warnings
    # funções com tag e auxiliares da biblioteca feitos para o corpo da pipeline (ex.: secret)
    tagged = {
        name
        for name, obj in vars(module).items()
        if hasattr(obj, "__pipeorc_tag__") or getattr(obj, "__pipeorc_helper__", False)
    }
    pipelines = {
        f.__name__: f.__pipeorc_pipeline__["name"]  # type: ignore[attr-defined]
        for f in tags.registered_pipelines()
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name not in pipelines:
            continue
        for stmt in node.body:  # só o corpo da função; os decorators ficam de fora
            for call in ast.walk(stmt):
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
                    name = call.func.id
                    if name in tagged or hasattr(builtins, name):
                        continue
                    warnings.append(
                        msg.WARN_UNTAGGED_CALL.format(
                            pipeline=pipelines[node.name], name=name, line=call.lineno
                        )
                    )
    return warnings


def _isolated_step_warnings(ir: dict[str, Any]) -> list[str]:
    consumed = {src for t in ir["tasks"] for src in list(t["inputs"].values()) + list(t["after"])}
    return [
        msg.WARN_ISOLATED_STEP.format(pipeline=ir["pipeline"]["name"], step=t["id"])
        for t in ir["tasks"]
        if not t["inputs"] and not t["after"] and t["id"] not in consumed and len(ir["tasks"]) > 1
    ]


def discover(path: pathlib.Path) -> dict[str, Any]:
    path = path.resolve()
    module = _import_module(path)
    pipelines = []
    warnings: list[str] = []
    for fn in tags.registered_pipelines():
        ir = build(fn, module_name=path.stem, module_path=str(path))
        d = canonical_dict(ir)
        pipelines.append(d)
        warnings.extend(_isolated_step_warnings(d))
    warnings.extend(_untagged_call_warnings(module, path))
    return {"pipelines": pipelines, "warnings": warnings}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("uso: python -m pipeorc.sdk.discovery <arquivo.py>", file=sys.stderr)
        return 2
    try:
        result = discover(pathlib.Path(argv[0]))
    except TagError as e:
        print(str(e), file=sys.stderr)
        return 3
    except Exception:
        traceback.print_exc()
        return 4
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    sys.stdout.flush()
    return 0


class DiscoveryError(Exception):
    """A descoberta em subprocesso falhou; `kind` diz como: "tags", "import" ou "timeout"."""

    def __init__(self, kind: str, detail: str) -> None:
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


def python_files(path: pathlib.Path) -> list[pathlib.Path]:
    """O próprio arquivo ou, numa pasta, os `.py` dela (sem os que começam por `_`)."""
    if path.is_dir():
        return sorted(p for p in path.glob("*.py") if not p.name.startswith("_"))
    return [path]


def discover_in_subprocess(path: pathlib.Path, python: str, timeout: float | None = None) -> dict[str, Any]:
    """Roda este módulo em subprocesso com o interpretador dado. Usada pela CLI e pelo servidor: o código
    do usuário nunca é importado no processo de quem chama (ADR-0003)."""
    import subprocess

    # no Windows, sem janela de console quando quem chama é o servidor em segundo plano
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            [python, "-m", "pipeorc.sdk.discovery", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=flags,
        )
    except subprocess.TimeoutExpired:
        raise DiscoveryError("timeout", f"a importação passou de {timeout:.0f} s") from None
    if proc.returncode == 3:
        raise DiscoveryError("tags", proc.stderr.strip())
    if proc.returncode != 0:
        raise DiscoveryError("import", proc.stderr.strip()[-2000:])
    return json.loads(proc.stdout)


def _utf8_streams() -> None:
    """Quem chama lê a saída como UTF-8. No Windows o padrão é a codificação do console (cp1252), e um acento
    na descrição da pipeline ou na mensagem de erro deixava a saída ilegível para a CLI."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


if __name__ == "__main__":
    _utf8_streams()
    raise SystemExit(main())
