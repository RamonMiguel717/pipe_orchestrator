"""S1-06 e S2-12 — env da IR e segredos chegam ao contêiner; o ambiente do servidor não vaza."""

from __future__ import annotations

import json

import pytest

from tests.docker.conftest import PY_IMAGE
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

pytestmark = pytest.mark.docker

SENHA = "s3nh4-muito-secreta"

SRC = """
import os
def ver(senha):
    print("a senha é", senha, flush=True)
    print("a url é", os.environ["DB_URL"], flush=True)
    return {
        "modo": os.environ.get("MODO"),
        "url_ok": os.environ.get("DB_URL") == f"postgres://app:{senha}@banco/db",
        "senha_len": len(senha),
        "vazou": "PIPEORC_VAZAMENTO" in os.environ,
        "home": os.environ.get("PIPEORC_HOME"),
    }
"""


def test_env_and_secrets_without_leaks(tmp_path, monkeypatch, server_factory):
    monkeypatch.setenv("PIPEORC_VAZAMENTO", "nao-deve-vazar")
    handle = server_factory()
    with handle.client() as client:
        assert client.put("/secrets/SENHA_DB", json={"value": SENHA}).status_code in (200, 201)
        executor = {
            "kind": "docker",
            "image": PY_IMAGE,
            "env": {"MODO": "teste", "DB_URL": "postgres://app:${secret:SENHA_DB}@banco/db"},
        }
        ir = inline_pipeline(
            "env", [("ver", "step", SRC, {"executor": executor, "params": {"senha": "${secret:SENHA_DB}"}})]
        )
        register_ir(client, ir)
        run = run_and_wait(client, "env", timeout=120)
        assert run["state"] == "SUCCESS", run
        workdir = handle.home / "runs" / run["id"] / "ver" / "attempt-1"
        out = json.loads((workdir / "outputs.json").read_text(encoding="utf-8"))
        assert out == {"modo": "teste", "url_ok": True, "senha_len": len(SENHA), "vazou": False, "home": None}
        logs = client.get(f"/runs/{run['id']}/tasks/ver/attempts/1/logs").text
        assert "a senha é ***" in logs and "postgres://app:***@banco/db" in logs
        for path in workdir.glob("*.json"):
            assert SENHA not in path.read_text(encoding="utf-8"), path.name
        assert SENHA not in json.dumps(client.get(f"/runs/{run['id']}/tasks").json())
