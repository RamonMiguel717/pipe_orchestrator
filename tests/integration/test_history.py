"""Histórico por período e retenção (S2-16, S2-17)."""

from __future__ import annotations

import pathlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import text

from pipeorc.server.storage.db import make_engine
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

QUICK = [("a", "step", "def a():\n    print('ok')\n    return 1\n", {})]


def _age_runs(live_server, run_ids: list[str], days: int) -> None:
    engine = make_engine(live_server.settings.db_url)
    when = (datetime.now(UTC).replace(tzinfo=None) - timedelta(days=days)).isoformat(sep=" ")
    with engine.begin() as conn:
        for rid in run_ids:
            conn.execute(text("UPDATE runs SET created_at = :w WHERE id = :id"), {"w": when, "id": rid})
    engine.dispose()


def test_period_filters(client, live_server):
    register_ir(client, inline_pipeline("hist", QUICK))
    old = [run_and_wait(client, "hist")["id"] for _ in range(2)]
    recent = run_and_wait(client, "hist")["id"]
    _age_runs(live_server, old, days=10)

    today = datetime.now().date().isoformat()
    tomorrow = (datetime.now().date() + timedelta(days=1)).isoformat()
    items = client.get("/runs", params={"since": today}).json()["items"]
    assert [r["id"] for r in items] == [recent]
    week_ago = (datetime.now() - timedelta(days=7)).date().isoformat()
    items = client.get("/runs", params={"until": week_ago}).json()["items"]
    assert sorted(r["id"] for r in items) == sorted(old)
    both = client.get("/runs", params={"since": "2000-01-01", "until": tomorrow, "pipeline": "hist"}).json()
    assert len(both["items"]) == 3
    utc = client.get(
        "/runs",
        params={"since": (datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=1)).isoformat() + "Z"},
    ).json()
    assert [r["id"] for r in utc["items"]] == [recent]
    bad = client.get("/runs", params={"since": "ontem"})
    assert bad.status_code == 422 and "since" in bad.json()["error"]["message"]

    detail = client.get(f"/runs/{recent}").json()
    att = detail["tasks"][0]["attempts"][0]
    assert att["number"] == 1 and att["started_at"] and att["finished_at"]  # duração por tarefa


def test_prune_dry_run_keep_and_days(client, live_server):
    register_ir(client, inline_pipeline("p1", QUICK))
    register_ir(client, inline_pipeline("p2", QUICK))
    p1 = [run_and_wait(client, "p1")["id"] for _ in range(3)]
    p2 = [run_and_wait(client, "p2")["id"] for _ in range(2)]
    runs_dir = pathlib.Path(live_server.home) / "runs"

    assert client.post("/runs:prune", json={}).status_code == 422  # nenhuma regra

    dry = client.post("/runs:prune", json={"keep": 1, "dry_run": True}).json()
    assert dry["dry_run"] is True and dry["count"] == 3 and dry["freed_bytes"] > 0
    assert all((runs_dir / rid).exists() for rid in p1 + p2)  # nada apagado

    done = client.post("/runs:prune", json={"keep": 1}).json()
    assert done["count"] == 3 and set(done["run_ids"]) == {p1[0], p1[1], p2[0]}
    assert not (runs_dir / p1[0]).exists() and (runs_dir / p1[2]).exists()
    assert client.get(f"/runs/{p1[0]}").status_code == 404
    assert client.get(f"/runs/{p1[2]}").status_code == 200

    _age_runs(live_server, [p2[1]], days=40)
    by_age = client.post("/runs:prune", json={"days": 30}).json()
    assert by_age["run_ids"] == [p2[1]]
    assert [r["id"] for r in client.get("/runs").json()["items"]] == [p1[2]]


def test_prune_uses_configuration_and_skips_active_runs(server_factory):
    server = server_factory(retention_max_runs=1)
    with server.client() as client:
        register_ir(client, inline_pipeline("cfg", QUICK))
        ids = [run_and_wait(client, "cfg")["id"] for _ in range(2)]
        slow = "import time\ndef s():\n    time.sleep(3)\n"
        register_ir(client, inline_pipeline("ativa", [("s", "step", slow, {})]))
        active = client.post("/runs", json={"pipeline": "ativa"}).json()["id"]
        res = client.post("/runs:prune", json={}).json()
        assert res["run_ids"] == [ids[0]]  # regra do config.toml; o run ativo nunca entra
        assert client.get(f"/runs/{active}").status_code == 200
