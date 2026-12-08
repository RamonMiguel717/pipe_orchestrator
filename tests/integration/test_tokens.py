"""Tokens da API (S2-15)."""

from __future__ import annotations

import re

import httpx
from typer.testing import CliRunner

from pipeorc.cli.main import app


def test_every_route_except_health_requires_token(live_server):
    """Percorre todas as rotas do OpenAPI sem token: só /health responde; o resto dá 401.

    Exceção: o webhook de entrada (S4-11) se autentica pelo token do próprio caminho, sem Bearer;
    com um token qualquer ele responde 404, sem dizer se a pipeline existe.
    """
    spec = httpx.get(live_server.base_url + "/api/openapi.json").json()
    checked = 0
    with httpx.Client(base_url=live_server.base_url, timeout=10) as anon:
        for path, methods in spec["paths"].items():
            url = re.sub(r"\{[^}]+\}", "x", path)  # parâmetros de caminho com um valor qualquer
            for method in methods:
                r = anon.request(method.upper(), url, json={})
                if path == "/api/v1/health":
                    assert r.status_code == 200
                elif path == "/api/v1/hooks/{pipeline}/{token}":
                    assert r.status_code == 404, f"{method.upper()} {path} respondeu {r.status_code}"
                else:
                    assert r.status_code == 401, f"{method.upper()} {path} respondeu {r.status_code}"
                    assert r.json()["error"]["code"] == "unauthorized"
                checked += 1
    assert checked >= 30  # todas as rotas das Sprints 0 e 2


def test_create_list_use_and_revoke(client, live_server):
    created = client.post("/tokens", json={"label": "integração"})
    assert created.status_code == 201
    body = created.json()
    token, token_id = body["token"], body["id"]
    assert token.startswith("po_") and body["label"] == "integração"

    listed = client.get("/tokens").json()
    assert {t["id"] for t in listed} >= {token_id}
    assert all("token" not in t for t in listed)  # o valor só aparece na criação
    assert sum(1 for t in listed if t["current"]) == 1

    db = (live_server.home / "pipeorc.db").read_bytes()
    wal = live_server.home / "pipeorc.db-wal"
    assert token.encode() not in db and (not wal.exists() or token.encode() not in wal.read_bytes())

    with live_server.client(token=token) as other:
        assert other.get("/pipelines").status_code == 200
        assert any(t["current"] and t["id"] == token_id for t in other.get("/tokens").json())
    revoked = client.post(f"/tokens/{token_id}:revoke")
    assert revoked.status_code == 200 and revoked.json()["revoked_at"]
    with live_server.client(token=token) as other:
        r = other.get("/pipelines")
        assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"
    assert token_id not in {t["id"] for t in client.get("/tokens").json()}
    assert token_id in {t["id"] for t in client.get("/tokens", params={"include_revoked": "true"}).json()}
    assert client.post("/tokens/nao-existe:revoke").status_code == 404


def test_revoking_cli_token_and_local_reset(live_server, monkeypatch):
    runner = CliRunner()
    monkeypatch.setenv("PIPEORC_HOME", str(live_server.home))
    monkeypatch.setenv("PIPEORC_PORT", str(live_server.settings.port))
    env = {"COLUMNS": "220"}
    current = [t for t in _json(runner.invoke(app, ["token", "list", "--json"], env=env)) if t["current"]][0]
    out = runner.invoke(app, ["token", "revoke", current["id"]], env=env)
    assert out.exit_code == 0 and "pipeorc token reset" in out.output
    refused = runner.invoke(app, ["pipelines"], env=env)  # 401
    assert refused.exit_code == 1
    assert "recusou o token" in refused.output and "pipeorc token reset" in refused.output
    reset = runner.invoke(app, ["token", "reset"], env=env)
    assert reset.exit_code == 0 and "po_" in reset.output
    assert runner.invoke(app, ["pipelines"], env=env).exit_code == 0
    created = runner.invoke(app, ["token", "create", "--label", "ci"], env=env)
    assert created.exit_code == 0 and "não será mostrado de novo" in created.output


def _json(result):
    import json

    assert result.exit_code == 0, result.output
    return json.loads(result.output)
