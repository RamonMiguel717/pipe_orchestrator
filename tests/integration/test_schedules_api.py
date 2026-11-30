"""Agendamentos pela API (S2-01, S2-02)."""

from __future__ import annotations

import copy

from pipeorc.sdk.discovery import discover
from tests.integration.conftest import inline_pipeline, register_example, register_ir

QUICK = [("a", "step", "def a():\n    return 1\n", {})]


def test_crud_preview_and_validation(client):
    register_ir(client, inline_pipeline("agendada", QUICK))
    r = client.post(
        "/schedules",
        json={"pipeline": "agendada", "cron": "*/30 8-18 * * 1-5", "timezone": "America/Sao_Paulo"},
    )
    assert r.status_code == 201, r.text
    sch = r.json()
    assert sch["pipeline_name"] == "agendada" and sch["source"] == "manual" and sch["enabled"] is True
    assert sch["missed_policy"] == "skip" and sch["overlap_policy"] == "skip"
    assert sch["next_fire_at"] and len(sch["upcoming"]) == 3 and sch["upcoming"][0] == sch["next_fire_at"]

    assert [s["id"] for s in client.get("/schedules", params={"pipeline": "agendada"}).json()] == [sch["id"]]
    assert client.get(f"/schedules/{sch['id']}").json()["cron"] == "*/30 8-18 * * 1-5"

    off = client.patch(f"/schedules/{sch['id']}", json={"enabled": False}).json()
    assert off["enabled"] is False and off["next_fire_at"] is None and off["upcoming"] == []
    on = client.patch(
        f"/schedules/{sch['id']}",
        json={"enabled": True, "missed_policy": "run_once", "overlap_policy": "queue"},
    ).json()
    assert on["enabled"] is True and on["next_fire_at"] and on["missed_policy"] == "run_once"
    moved = client.patch(f"/schedules/{sch['id']}", json={"cron": "0 6 * * *", "timezone": "UTC"}).json()
    assert moved["next_fire_at"].endswith("T06:00:00.000Z")

    bad = client.post("/schedules", json={"pipeline": "agendada", "cron": "toda manhã"})
    assert bad.status_code == 422 and "Expressão cron inválida" in bad.json()["error"]["message"]
    bad_tz = client.patch(f"/schedules/{sch['id']}", json={"timezone": "Marte/Olimpo"})
    assert bad_tz.status_code == 422 and "Fuso horário desconhecido" in bad_tz.json()["error"]["message"]
    bad_policy = client.post(
        "/schedules", json={"pipeline": "agendada", "cron": "0 6 * * *", "missed_policy": "x"}
    )
    assert bad_policy.status_code == 422
    assert client.post("/schedules", json={"pipeline": "nao_existe", "cron": "0 6 * * *"}).status_code == 404

    preview = client.get("/schedules:preview", params={"cron": "0 6 * * *", "timezone": "UTC"})
    assert preview.status_code == 200 and len(preview.json()["upcoming"]) == 3
    assert client.get("/schedules:preview", params={"cron": "xx"}).status_code == 422

    assert client.delete(f"/schedules/{sch['id']}").status_code == 204
    assert client.get(f"/schedules/{sch['id']}").status_code == 404
    assert client.get("/schedules").json() == []


def test_schedule_from_tags_enabled_and_synced(client, exemplo_etl):
    reg = register_example(client, exemplo_etl)
    sch = reg["schedule"]
    assert sch["source"] == "definition" and sch["enabled"] is True and sch["cron"] == "0 6 * * *"
    pipe = client.get("/pipelines/etl_vendas").json()
    assert pipe["schedules_enabled"] == 1 and pipe["next_fire_at"] == sch["next_fire_at"]

    client.patch(f"/schedules/{sch['id']}", json={"enabled": False})
    ir = discover(exemplo_etl)["pipelines"][0]
    changed = copy.deepcopy(ir)
    changed["pipeline"]["schedule"] = {"cron": "30 7 * * *"}
    again = register_ir(client, changed)
    assert again["schedule"]["id"] == sch["id"] and again["schedule"]["cron"] == "30 7 * * *"
    assert again["schedule"]["enabled"] is False  # a pessoa desabilitou: o registro respeita

    client.patch(f"/schedules/{sch['id']}", json={"enabled": True})
    removed = copy.deepcopy(ir)
    removed["pipeline"]["schedule"] = None
    final = register_ir(client, removed)
    assert final["schedule"]["enabled"] is False  # schedule= saiu do código
    assert len(client.get("/schedules").json()) == 1


def test_register_rejects_invalid_cron_in_definition(client):
    ir = inline_pipeline("cron_ruim", QUICK, schedule="todo dia")
    r = client.post("/pipelines:register", json=ir)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "pipeline.schedule.cron"
    assert client.get("/pipelines/cron_ruim").status_code == 404
