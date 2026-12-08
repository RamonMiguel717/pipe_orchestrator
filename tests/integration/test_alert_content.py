"""S4-03 — o alerta traz pipeline, run, passo que falhou, final do log e link; falha no envio é registrada
e não afeta o run."""

from __future__ import annotations

import time

from scripts.smtp_local import FakeSMTPServer
from tests.helpers.http_receiver import Receiver
from tests.integration.conftest import inline_pipeline, register_ir, run_and_wait

NOISY = """def ruidoso():
    for i in range(100):
        print(f'linha {i:03d}')
    raise RuntimeError('estourou na linha 99')
"""


def _deliveries(client, run_id: str) -> list[dict]:
    deadline = time.time() + 20
    while time.time() < deadline:
        rows = client.get(f"/runs/{run_id}/alerts").json()
        if rows:
            return rows
        time.sleep(0.1)
    return []


def test_event_has_failed_task_log_tail_and_link(server_factory):
    handle = server_factory(public_url="https://pipeorc.empresa.local/")
    with Receiver() as hook, handle.client() as client:
        ir = inline_pipeline(
            "relatorio",
            [
                ("ler", "extract", "def ler():\n    return [1, 2]\n", {}),
                ("ruidoso", "transform", NOISY, {"inputs": {"x": "ler"}}),
            ],
        )
        ir["tasks"][1]["code"]["source"] = NOISY.replace("ruidoso()", "ruidoso(x)")
        register_ir(client, ir)
        client.post("/pipelines/relatorio/alerts", json={"channel": "webhook", "target": hook.url})
        run = run_and_wait(client, "relatorio")
        assert hook.event.wait(20)
    event = hook.received[0]["json"]
    assert event["pipeline"] == "relatorio" and event["version"] == 1
    assert event["run_id"] == run["id"] and event["failed_task"] == "ruidoso"
    assert event["url"] == f"https://pipeorc.empresa.local/runs/{run['id']}"
    assert event["test"] is False and event["trigger"] == run["trigger"]
    tail = event["log_tail"]
    assert "estourou na linha 99" in tail
    assert "linha 099" in tail and "linha 000" not in tail, "só o final do log"
    assert len(tail.splitlines()) <= 40 and len(tail.encode("utf-8")) <= 4096
    assert event["error"] == "RuntimeError: estourou na linha 99"  # a exceção, não o código de saída


def test_email_body_has_the_same_content(server_factory):
    with FakeSMTPServer() as smtp:
        handle = server_factory(smtp_host="127.0.0.1", smtp_port=smtp.port, smtp_tls="none")
        with handle.client() as client:
            register_ir(client, inline_pipeline("relatorio", [("ruidoso", "step", NOISY, {})]))
            client.post("/pipelines/relatorio/alerts", json={"channel": "email", "target": "ops@empresa.com"})
            run = run_and_wait(client, "relatorio")
            assert _deliveries(client, run["id"])[0]["status"] == "sent"
        text = smtp.inbox.messages[0].message.get_body(("plain",)).get_content()
    assert "A pipeline relatorio (versão 1) falhou." in text
    assert f"Run: {run['id']}" in text
    assert "Passo que falhou: ruidoso" in text
    assert "Erro: RuntimeError: estourou na linha 99" in text
    assert f"/runs/{run['id']}" in text
    assert "Final do log:" in text and "estourou na linha 99" in text


def test_send_failures_are_recorded_and_do_not_change_the_run(server_factory):
    handle = server_factory()  # sem [alerts.smtp]
    with Receiver(status=500) as broken, handle.client() as client:
        register_ir(client, inline_pipeline("relatorio", [("ruidoso", "step", NOISY, {})]))
        client.post("/pipelines/relatorio/alerts", json={"channel": "email", "target": "ops@empresa.com"})
        client.post("/pipelines/relatorio/alerts", json={"channel": "webhook", "target": broken.url})
        client.post(
            "/pipelines/relatorio/alerts", json={"channel": "webhook", "target": "http://127.0.0.1:9/nada"}
        )
        client.post(
            "/pipelines/relatorio/alerts", json={"channel": "webhook", "target": "${secret:NAO_EXISTE}"}
        )
        run = run_and_wait(client, "relatorio")
        deadline = time.time() + 30
        rows: list[dict] = []
        while time.time() < deadline and len(rows) < 4:
            rows = client.get(f"/runs/{run['id']}/alerts").json()
            time.sleep(0.2)
        again = client.get(f"/runs/{run['id']}").json()
    assert len(rows) == 4 and all(r["status"] == "failed" for r in rows)
    errors = [r["error"] for r in rows]
    assert "o servidor de e-mail não está configurado: preencha [alerts.smtp] no config.toml" in errors
    assert "o webhook respondeu 500" in errors
    assert any(e.startswith("o webhook não respondeu") for e in errors)
    assert "o segredo 'NAO_EXISTE' não existe; crie com: pipeorc secrets set NAO_EXISTE" in errors
    assert len(broken.received) == 2, "duas tentativas no webhook"
    assert again["state"] == "FAILED" and again["error"] == run["error"]
    assert again["finished_at"] == run["finished_at"]
