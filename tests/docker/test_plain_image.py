"""S1-03 — o runner funciona numa imagem Python sem nada do produto instalado (runner montado)."""

from __future__ import annotations

import json

import pytest

from tests.docker.conftest import PY_IMAGE, LogSink, make_ctx

pytestmark = pytest.mark.docker

CHECK = """
import importlib.metadata, importlib.util, sys
def checar():
    instalados = sorted(d.metadata["Name"].lower() for d in importlib.metadata.distributions())
    return {
        "terceiros": [
            m for m in ("pydantic", "fastapi", "httpx", "yaml", "docker") if importlib.util.find_spec(m)
        ],
        "pipeorc_instalado": "pipeorc" in instalados,
        "python": sys.version.split()[0],
    }
"""


async def test_runner_in_plain_python_image(tmp_path, executor, docker_client):
    assert docker_client.images.get(PY_IMAGE)
    ctx = make_ctx(tmp_path, CHECK, "checar", image=PY_IMAGE)
    logs = LogSink()
    result = await executor.run(ctx, logs)
    assert result.ok, logs.text
    out = json.loads((ctx.workdir / "outputs.json").read_text(encoding="utf-8"))
    assert out == {"terceiros": [], "pipeorc_instalado": False, "python": out["python"]}
    assert out["python"].startswith("3.12")
