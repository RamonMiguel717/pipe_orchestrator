"""S4-06 — o plugin de exemplo (`exemplos/plugin-exemplo/`), instalado de verdade com pip, adiciona o tipo
`exemplo.sql`: aparece na paleta (/action-types), vira tag importável e executa com o gancho `on_result`.

O pacote é instalado com `pip install --target` numa pasta temporária, que entra no `sys.path` do servidor
de teste e no `PYTHONPATH` dos subprocessos (descoberta e runner). Nada é instalado no `.venv` (DoR R4).
"""

from __future__ import annotations

import importlib
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys

import pytest

from tests.integration.conftest import run_and_wait

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN_SRC = ROOT / "exemplos" / "plugin-exemplo"


@pytest.fixture(scope="module")
def plugin_site(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    work = tmp_path_factory.mktemp("plugin")
    src = work / "src"
    shutil.copytree(PLUGIN_SRC, src, ignore=shutil.ignore_patterns("build", "*.egg-info", "__pycache__"))
    site = work / "site"
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", "--no-index", "--no-build-isolation", "--no-deps"]
        + ["--target", str(site), str(src)],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, proc.stderr
    return site


@pytest.fixture
def installed(plugin_site: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    monkeypatch.syspath_prepend(str(plugin_site))
    old = os.environ.get("PYTHONPATH", "")
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(p for p in (str(plugin_site), old) if p))
    importlib.invalidate_caches()
    return plugin_site


def _vendas_db(path: pathlib.Path) -> pathlib.Path:
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE vendas (loja TEXT, total REAL)")
        conn.executemany(
            "INSERT INTO vendas VALUES (?, ?)", [("centro", 10.0), ("norte", 2.5), ("centro", 4.0)]
        )
    return path


def test_example_plugin_end_to_end(installed, server_factory, tmp_path):
    handle = server_factory()  # sem registro pronto: lê os entry points reais
    pipeline_file = tmp_path / "pipeline_vendas_sql.py"
    shutil.copy(PLUGIN_SRC / "pipeline_vendas_sql.py", pipeline_file)
    banco = _vendas_db(tmp_path / "vendas.db")
    with handle.client() as client:
        plugins = {p["name"]: p for p in client.get("/info").json()["plugins"]}
        assert plugins["exemplo.sql"]["state"] == "ok"
        assert plugins["exemplo.sql"]["package"] == "pipeorc-plugin-exemplo"
        types = {t["name"]: t for t in client.get("/action-types").json()}
        assert types["exemplo.sql"]["label"] == "Consulta SQL"
        assert types["exemplo.sql"]["icon"] == "database"

        r = client.post("/pipelines:register-file", json={"path": str(pipeline_file)})
        assert r.status_code == 201, r.text
        tasks = {t["id"]: t for t in r.json()["files"][0]["pipelines"][0]["tasks"]}
        assert tasks["vendas_por_loja"]["type"] == "exemplo.sql"

        run = run_and_wait(client, "vendas_sql", {"banco": str(banco)})
        assert run["state"] == "SUCCESS", run
        logs = client.get(f"/runs/{run['id']}/tasks/mostrar/attempts/1/logs").text
        assert "centro: 14.00" in logs and "norte: 2.50" in logs


def test_tag_without_plugin_explains_how_to_install():
    proc = subprocess.run(
        [sys.executable, "-c", "from pipeorc.tags import exemplo"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    assert proc.returncode != 0
    assert "nenhum tipo de ação instalado com o prefixo 'exemplo'" in proc.stderr
    assert "pipx inject pipeorc" in proc.stderr


def test_example_plugin_own_conformance_tests_pass(installed, plugin_site):
    """O teste de conformidade do próprio plugin (o que todo autor de plugin roda) passa."""
    src = plugin_site.parent / "src"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(src / "tests")],
        capture_output=True,
        text=True,
        cwd=src,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "2 passed" in proc.stdout
