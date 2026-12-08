"""S4-02 — canais de fábrica e-mail (SMTP) e webhook; regra "alertar em falha" por pipeline (API)."""

from __future__ import annotations

import time

import pytest

from scripts.smtp_local import FakeSMTPServer
from tests.helpers.http_receiver import Receiver
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

FAIL = "def quebrar():\n    print('lendo arquivo')\n    raise RuntimeError('arquivo vazio')\n"
OK = "def tudo_bem():\n    return 1\n"


def _deliveries(client, run_id: str, timeout: float = 20) -> list[dict]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        rows = client.get(f"/runs/{run_id}/alerts").json()
        if rows:
            return rows
        time.sleep(0.1)
    return []


@pytest.fixture
def smtp():
    with FakeSMTPServer() as server:
        yield server


@pytest.fixture
def alert_server(server_factory, smtp):
    return server_factory(
        smtp_host="127.0.0.1", smtp_port=smtp.port, smtp_tls="none", smtp_sender="pipeorc@teste.local"
    )


def test_email_rule_alerts_on_failure_only(alert_server, smtp):
    with alert_server.client() as client:
        register_ir(client, inline_pipeline("vendas", [("quebrar", "step", FAIL, {})]))
        register_ir(client, inline_pipeline("estoque", [("tudo_bem", "step", OK, {})]))
        r = client.post(
            "/pipelines/vendas/alerts", json={"channel": "email", "target": "ops@empresa.com, ti@empresa.com"}
        )
        assert r.status_code == 201, r.text
        rule = r.json()
        assert rule["channel"] == "email" and rule["enabled"] is True
        client.post("/pipelines/estoque/alerts", json={"channel": "email", "target": "ops@empresa.com"})
        assert [x["id"] for x in client.get("/pipelines/vendas/alerts").json()] == [rule["id"]]

        failed = run_and_wait(client, "vendas")
        assert failed["state"] == "FAILED"
        (delivery,) = _deliveries(client, failed["id"])
        assert delivery["status"] == "sent" and delivery["error"] is None
        assert delivery["rule_id"] == rule["id"] and delivery["channel"] == "email"
        (mail,) = smtp.inbox.messages
        assert mail.recipients == ["ops@empresa.com", "ti@empresa.com"]
        assert mail.message["Subject"] == f"[pipeorc] Falha em vendas (run {failed['id'][:8]})"
        assert mail.message["From"] == "pipeorc@teste.local"

        ok = run_and_wait(client, "estoque")
        assert ok["state"] == "SUCCESS"
        time.sleep(1)
        assert client.get(f"/runs/{ok['id']}/alerts").json() == []
        assert len(smtp.inbox.messages) == 1


def test_webhook_rule_posts_the_event_as_json(alert_server):
    with Receiver() as hook, alert_server.client() as client:
        register_ir(client, inline_pipeline("vendas", [("quebrar", "step", FAIL, {})]))
        assert (
            client.post(
                "/pipelines/vendas/alerts", json={"channel": "webhook", "target": hook.url}
            ).status_code
            == 201
        )
        run = run_and_wait(client, "vendas")
        assert hook.event.wait(20)
        event = hook.received[0]["json"]
        assert event["pipeline"] == "vendas" and event["run_id"] == run["id"]
        assert event["state"] == "FAILED" and event["failed_task"] == "quebrar"
        assert _deliveries(client, run["id"])[0]["status"] == "sent"


def test_webhook_target_can_come_from_the_vault(alert_server):
    with Receiver() as hook, alert_server.client() as client:
        assert client.put("/secrets/URL_ALERTA", json={"value": hook.url}).status_code in (200, 201)
        register_ir(client, inline_pipeline("vendas", [("quebrar", "step", FAIL, {})]))
        r = client.post(
            "/pipelines/vendas/alerts", json={"channel": "webhook", "target": "${secret:URL_ALERTA}"}
        )
        assert r.status_code == 201 and r.json()["target"] == "${secret:URL_ALERTA}"
        run = run_and_wait(client, "vendas")
        assert hook.event.wait(20)
        delivery = _deliveries(client, run["id"])[0]
        assert delivery["status"] == "sent"
        assert delivery["target"] == "${secret:URL_ALERTA}", "o registro não mostra o valor do segredo"


def test_rule_validation_test_send_and_delete(alert_server, smtp):
    with alert_server.client() as client:
        register_ir(client, inline_pipeline("vendas", [("tudo_bem", "step", OK, {})]))
        channels = [c["name"] for c in client.get("/alert-channels").json()]
        assert channels == ["email", "webhook"]
        for body, msg in (
            ({"channel": "email", "target": "nao-e-email"}, "endereço de e-mail inválido"),
            ({"channel": "webhook", "target": "ftp://x"}, "URL inválida"),
            ({"channel": "sms", "target": "123"}, "canal desconhecido: 'sms'"),
            ({"channel": "email", "target": "  "}, "informe o destino"),
        ):
            r = client.post("/pipelines/vendas/alerts", json=body)
            assert r.status_code == 422 and msg in r.json()["error"]["message"], r.text
        rule = client.post(
            "/pipelines/vendas/alerts", json={"channel": "email", "target": "ops@empresa.com"}
        ).json()
        sent = client.post(f"/alerts/{rule['id']}:test").json()
        assert sent["status"] == "sent" and sent["run_id"] is None
        assert smtp.inbox.messages[-1].message["Subject"] == "[pipeorc] Teste de alerta: vendas"
        assert client.delete(f"/pipelines/vendas/alerts/{rule['id']}").status_code == 204
        assert client.get("/pipelines/vendas/alerts").json() == []
        assert client.delete(f"/pipelines/vendas/alerts/{rule['id']}").status_code == 404


def test_deleting_the_pipeline_removes_rules_and_deliveries(alert_server):
    with alert_server.client() as client:
        register_ir(client, inline_pipeline("vendas", [("quebrar", "step", FAIL, {})]))
        client.post("/pipelines/vendas/alerts", json={"channel": "email", "target": "ops@empresa.com"})
        run = run_and_wait(client, "vendas")
        assert _deliveries(client, run["id"])
        assert client.delete("/pipelines/vendas").status_code == 204
        register_ir(client, inline_pipeline("vendas", [("quebrar", "step", FAIL, {})]))
        assert client.get("/pipelines/vendas/alerts").json() == []
