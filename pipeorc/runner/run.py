"""Executa UMA tentativa de tarefa a partir de um diretório de trabalho (ADR-0009). SÓ BIBLIOTECA PADRÃO.

Diretório da tentativa:
  task.json     {"task_id", "attempt", "code": {...}, "params": {...}, "project_dir": "...", "run_dir": "...",
                 "attempt_dir": "<tarefa>/attempt-<n>" (só no contêiner: tentativa relativa ao run_dir)}
  inputs.json   {parâmetro: valor | {"$artifact": "<caminho relativo ao run_dir>", "format": "pickle"}}
  outputs.json  escrito aqui: valor JSON, ou referência a artefato quando não serializável
  artifacts/    arquivos produzidos
Códigos de saída: 0 sucesso | 1 exceção na tarefa (traceback em stderr) | 2 erro de protocolo
"""

from __future__ import annotations

import importlib.util
import json
import os
import pickle
import sys
import traceback
from pathlib import Path
from typing import Any

EXIT_OK, EXIT_TASK_ERROR, EXIT_PROTOCOL = 0, 1, 2
SECRET_ENV_PREFIX = "PIPEORC_SECRET_"


def _resolve_secret(value: Any) -> Any:
    """`{"$secret": "NOME"}` no task.json vira o valor da variável PIPEORC_SECRET_NOME (S2-12)."""
    if isinstance(value, dict) and set(value) == {"$secret"}:
        name = value["$secret"]
        try:
            return os.environ[SECRET_ENV_PREFIX + name]
        except KeyError:
            raise ProtocolError(f"o segredo '{name}' não foi entregue à tarefa") from None
    return value


class ProtocolError(Exception):
    pass


_RUNNER_DIR = Path(__file__).resolve().parent
_SDK_TAGS = (_RUNNER_DIR.parent / "sdk" / "tags.py").resolve()


def _is_internal(filename: str) -> bool:
    try:
        path = Path(filename).resolve()
    except (OSError, ValueError):
        return False
    return path.parent == _RUNNER_DIR or path == _SDK_TAGS


def user_traceback(exc: BaseException) -> str:
    """Traceback sem os quadros do próprio runner e do decorator: começa no código do usuário."""
    frames = [f for f in traceback.extract_tb(exc.__traceback__) if not _is_internal(f.filename)]
    lines = ["Traceback (most recent call last):\n"] if frames else []
    lines += traceback.format_list(frames)
    lines += traceback.format_exception_only(type(exc), exc)
    return "".join(lines)


def _log(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def _load_json(path: Path, what: str) -> Any:
    if not path.exists():
        raise ProtocolError(f"{what} não encontrado: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ProtocolError(f"{what} inválido ({e})") from None


def _resolve_input(value: Any, run_dir: Path) -> Any:
    if isinstance(value, dict) and "$artifact" in value:
        p = run_dir / value["$artifact"]
        if value.get("format") == "pickle":
            with p.open("rb") as fh:
                return pickle.load(fh)  # noqa: S301 - artefato produzido pelo próprio runner
        if value.get("format") == "json":
            return json.loads(p.read_text(encoding="utf-8"))
        raise ProtocolError(f"formato de artefato desconhecido: {value.get('format')}")
    return value


def _load_callable(code: dict[str, Any], project_dir: Path | None, workdir: Path) -> Any:
    kind = code.get("kind")
    if kind == "module":
        path = Path(code["path"])
        if not path.is_absolute() and project_dir is not None:
            path = project_dir / path
        if not path.exists():
            raise ProtocolError(f"arquivo do módulo não encontrado: {path}")
        if project_dir is not None:
            sys.path.insert(0, str(project_dir))
        sys.path.insert(0, str(path.parent))
        spec = importlib.util.spec_from_file_location(code.get("module") or path.stem, path)
        if spec is None or spec.loader is None:
            raise ProtocolError(f"não foi possível carregar {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        fn = getattr(module, code["callable"], None)
        if fn is None:
            raise ProtocolError(f"função '{code['callable']}' não existe em {path}")
        return fn
    if kind == "inline":
        namespace: dict[str, Any] = {"__name__": f"pipeorc_inline_{code.get('entrypoint', 'task')}"}
        compiled = compile(code["source"], f"<inline:{code.get('entrypoint')}>", "exec")
        exec(compiled, namespace)  # noqa: S102 - código do usuário, executado fora do servidor por desenho
        fn = namespace.get(code["entrypoint"])
        if fn is None:
            raise ProtocolError(f"entrypoint '{code['entrypoint']}' não definido no código inline")
        return fn
    raise ProtocolError(f"tipo de código desconhecido: {kind}")


def _plugin_on_result(task_type: str, result: Any, ctx: dict[str, Any]) -> Any:
    """Tipo de plugin (`prefixo.nome`): o gancho opcional `on_result` transforma o retorno (DoR-8)."""
    import importlib.metadata  # só para tipo de plugin: fora da partida de todo passo

    eps = list(importlib.metadata.entry_points(group="pipeorc.action_types", name=task_type))
    if not eps:
        raise ProtocolError(
            f"o tipo '{task_type}' precisa do plugin instalado no Python que executa o passo "
            "(no executor Docker, dentro da imagem)"
        )
    obj = eps[0].load()
    if isinstance(obj, type):
        obj = obj()
    hook = getattr(obj, "on_result", None)
    return hook(result, ctx) if callable(hook) else result


def _write_output(result: Any, workdir: Path, run_dir: Path, attempt_dir: str | None = None) -> None:
    out = workdir / "outputs.json"
    try:
        out.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return
    except TypeError:
        pass
    artifacts = workdir / "artifacts"
    artifacts.mkdir(exist_ok=True)
    target = artifacts / "output.pkl"
    with target.open("wb") as fh:
        pickle.dump(result, fh)
    if attempt_dir:  # contêiner: a tentativa fica em /work, fora do diretório do run montado
        rel = f"{attempt_dir.rstrip('/')}/artifacts/{target.name}"
    else:
        rel = os.path.relpath(target, run_dir).replace(os.sep, "/")
    out.write_text(
        json.dumps({"$artifact": rel, "format": "pickle", "type": type(result).__name__}), encoding="utf-8"
    )


def run(workdir: Path) -> int:
    workdir = workdir.resolve()
    task = _load_json(workdir / "task.json", "task.json")
    inputs_raw = (
        _load_json(workdir / "inputs.json", "inputs.json") if (workdir / "inputs.json").exists() else {}
    )
    run_dir = Path(task.get("run_dir") or workdir.parent.parent)
    project_dir = Path(task["project_dir"]) if task.get("project_dir") else None
    code = task.get("code")
    if not isinstance(code, dict):
        raise ProtocolError("task.json sem 'code'")

    os.chdir(project_dir if project_dir and project_dir.exists() else workdir)
    # sempre sobrescreve: um valor herdado do ambiente do servidor apontaria para a tentativa errada
    os.environ["PIPEORC_TASK_ID"] = str(task.get("task_id", ""))
    os.environ["PIPEORC_WORKDIR"] = str(workdir)
    os.environ["PIPEORC_ARTIFACTS"] = str(workdir / "artifacts")
    (workdir / "artifacts").mkdir(exist_ok=True)

    fn = _load_callable(code, project_dir, workdir)
    kwargs = {k: _resolve_input(v, run_dir) for k, v in inputs_raw.items()}
    kwargs.update({k: _resolve_secret(v) for k, v in (task.get("params") or {}).items()})
    # a função decorada executa de verdade fora do modo de construção
    result = fn(**kwargs)
    task_type = str(task.get("type") or "")
    if "." in task_type:
        ctx = {
            "task_id": task.get("task_id"),
            "params": dict(kwargs),
            "workdir": str(workdir),
            "artifacts": str(workdir / "artifacts"),
        }
        result = _plugin_on_result(task_type, result, ctx)
    _write_output(result, workdir, run_dir, task.get("attempt_dir"))
    return EXIT_OK


def _write_error(workdir: Path, text: str) -> None:
    """Uma linha com a causa da falha (`Tipo: mensagem`), que o servidor mostra como erro do passo.

    O servidor mascara os segredos conhecidos antes de guardar; o traceback inteiro fica no log.
    """
    try:
        (workdir / "error.txt").write_text(" ".join(text.split())[:500], encoding="utf-8")
    except OSError:
        pass  # sem o arquivo, o servidor usa o código de saída


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        sys.stderr.write("uso: python -m pipeorc.runner <diretório da tentativa>\n")
        return EXIT_PROTOCOL
    workdir = Path(argv[0])
    (workdir / "error.txt").unlink(missing_ok=True)  # de uma verificação anterior do wait
    try:
        return run(workdir)
    except ProtocolError as e:
        sys.stderr.write(f"[pipeorc.runner] erro de protocolo: {e}\n")
        sys.stderr.flush()
        return EXIT_PROTOCOL
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        if code != 0:
            sys.stderr.write(f"[pipeorc.runner] a tarefa chamou sys.exit({code})\n")
            _write_error(workdir, f"a tarefa chamou sys.exit({e.code!r})")
        return EXIT_TASK_ERROR if code != 0 else EXIT_OK
    except BaseException as exc:
        sys.stderr.write("[pipeorc.runner] a tarefa falhou com exceção:\n")
        sys.stderr.write(user_traceback(exc))
        sys.stderr.flush()
        _write_error(workdir, "".join(traceback.format_exception_only(type(exc), exc)))
        return EXIT_TASK_ERROR
