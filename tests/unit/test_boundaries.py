"""S0-03 / S0-37 — fronteiras de pacotes (arquitetura §3).

- `pipeorc/__init__.py`, `pipeorc/sdk/{__init__,tags,errors,messages}.py` e `pipeorc/runner/*`
  usam SÓ biblioteca padrão.
- A CLI (exceto `local_ops`) e o SDK não importam `pipeorc.server`.
"""

from __future__ import annotations

import ast
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "pipeorc"

STDLIB_ONLY_FILES = [
    PKG / "__init__.py",
    PKG / "sdk" / "__init__.py",
    PKG / "sdk" / "tags.py",
    PKG / "sdk" / "errors.py",
    PKG / "sdk" / "messages.py",
    PKG / "sdk" / "secrets.py",
    PKG / "sdk" / "connect.py",
    PKG / "tags.py",
    PKG / "plugins" / "versions.py",
    *sorted((PKG / "runner").glob("*.py")),
]
STDLIB_ONLY_INTERNAL = {
    "pipeorc.sdk.tags",
    "pipeorc.sdk.errors",
    "pipeorc.sdk.messages",
    "pipeorc.sdk.secrets",
    "pipeorc.sdk.connect",
    "pipeorc.sdk",
    "pipeorc.runner",
}


def _imports(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("path", STDLIB_ONLY_FILES, ids=lambda p: str(p.relative_to(PKG)))
def test_stdlib_only_files(path: pathlib.Path):
    for name in _imports(path):
        top = name.split(".")[0]
        if name.startswith("pipeorc"):
            assert name in STDLIB_ONLY_INTERNAL or name.startswith("pipeorc.runner"), (
                f"{path.name} importa {name}"
            )
        else:
            assert top in sys.stdlib_module_names, (
                f"{path.name} importa '{name}', que não é biblioteca padrão"
            )


def test_pipeorc_importable_without_third_party(python: str):
    """Simula uma imagem Python sem nada instalado: bloqueia pydantic, httpx, fastapi, yaml, sqlalchemy."""
    code = (
        "import sys\n"
        "for m in ['pydantic','httpx','fastapi','yaml','sqlalchemy','alembic','typer','uvicorn','tomli_w']:\n"
        "    sys.modules[m] = None\n"
        "import pipeorc, pipeorc.runner.run\n"
        "from pipeorc import step, pipeline\n"
        "print('ok', pipeorc.__version__)\n"
    )
    r = subprocess.run([python, "-c", code], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("ok")


def _server_importers(folder: pathlib.Path, allow: set[str]) -> list[str]:
    bad = []
    for path in sorted(folder.rglob("*.py")):
        if path.name in allow:
            continue
        for name in _imports(path):
            if name == "pipeorc.server" or name.startswith("pipeorc.server."):
                bad.append(f"{path.relative_to(PKG)} -> {name}")
    return bad


def test_cli_does_not_import_server():
    bad = _server_importers(PKG / "cli", allow={"local_ops.py"})
    assert not bad, "a CLI só fala com o servidor pela API: " + ", ".join(bad)


def test_sdk_and_ir_do_not_import_server():
    bad = _server_importers(PKG / "sdk", allow=set()) + _server_importers(PKG / "ir", allow=set())
    assert not bad, ", ".join(bad)
