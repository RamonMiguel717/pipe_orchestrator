"""Canais de alerta de fábrica: e-mail (SMTP) e webhook (DoR-11). Seguem `pipeorc.plugins.AlertChannel`."""

from __future__ import annotations

import asyncio
import re
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

import httpx

from pipeorc.plugins.protocols import AlertEvent
from pipeorc.server.config import Settings

EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")
WEBHOOK_TIMEOUT_S = 10.0
WEBHOOK_ATTEMPTS = 2


class AlertSendError(Exception):
    """Falha de envio com mensagem para quem lê o registro do alerta."""


def split_emails(target: str) -> list[str]:
    return [p.strip() for p in re.split(r"[,;]", target) if p.strip()]


def subject(event: AlertEvent) -> str:
    if event.test:
        return f"[pipeorc] Teste de alerta: {event.pipeline}"
    return f"[pipeorc] Falha em {event.pipeline} (run {event.run_id[:8]})"


def body(event: AlertEvent) -> str:
    if event.test:
        head = [
            f"Este é um alerta de teste da pipeline {event.pipeline}.",
            "Se ele chegou, a regra está funcionando.",
        ]
    else:
        head = [
            f"A pipeline {event.pipeline} (versão {event.version}) falhou.",
            "",
            f"Run: {event.run_id}",
            f"Passo que falhou: {event.failed_task or '(o run não chegou a começar)'}",
            f"Erro: {event.error or '-'}",
            f"Início: {event.started_at or '-'}   Fim: {event.finished_at or '-'}   Disparo: {event.trigger}",
        ]
    lines = [*head, "", f"Abrir na interface: {event.url}"]
    if event.log_tail:
        lines += ["", "Final do log:", event.log_tail]
    return "\n".join(lines) + "\n"


class EmailChannel:
    name = "email"
    config_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"target": {"type": "string", "description": "endereços separados por vírgula"}},
        "required": ["target"],
    }
    requires_pipeorc = ">=0.5"

    def __init__(self, settings: Settings):
        self.settings = settings

    @staticmethod
    def check_target(target: str) -> str | None:
        emails = split_emails(target)
        if target.startswith("${secret:"):
            return None
        if not emails or any(not EMAIL_RE.match(e) for e in emails):
            return f"endereço de e-mail inválido: {target!r} (separe vários com vírgula)"
        return None

    async def send(self, event: AlertEvent, config: dict[str, Any]) -> None:
        await asyncio.to_thread(self._send_sync, event, config)

    def _send_sync(self, event: AlertEvent, config: dict[str, Any]) -> None:
        s = self.settings
        if not s.smtp_host:
            raise AlertSendError(
                "o servidor de e-mail não está configurado: preencha [alerts.smtp] no config.toml"
            )
        to = split_emails(str(config.get("target", "")))
        if not to:
            raise AlertSendError("a regra não tem endereço de e-mail")
        msg = EmailMessage()
        msg["Subject"] = subject(event)
        msg["From"] = s.smtp_sender or s.smtp_user or "pipeorc@localhost"
        msg["To"] = ", ".join(to)
        msg.set_content(body(event))
        try:
            if s.smtp_tls == "ssl":
                server: smtplib.SMTP = smtplib.SMTP_SSL(
                    s.smtp_host, s.smtp_port, timeout=s.smtp_timeout_s, context=ssl.create_default_context()
                )
            else:
                server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=s.smtp_timeout_s)
            with server:
                if s.smtp_tls == "starttls":
                    server.starttls(context=ssl.create_default_context())
                password = str(config.get("smtp_password") or "")
                if s.smtp_user:
                    server.login(s.smtp_user, password)
                server.send_message(msg)
        except (OSError, smtplib.SMTPException) as e:
            raise AlertSendError(
                f"o servidor de e-mail {s.smtp_host}:{s.smtp_port} recusou ou não respondeu: {e}"
            ) from e


class WebhookChannel:
    name = "webhook"
    config_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"target": {"type": "string", "description": "URL http(s); pode ser ${secret:nome}"}},
        "required": ["target"],
    }
    requires_pipeorc = ">=0.5"

    @staticmethod
    def check_target(target: str) -> str | None:
        if target.startswith("${secret:") or re.match(r"^https?://\S+$", target):
            return None
        return f"URL inválida: {target!r} (use http:// ou https://, ou ${{secret:nome}})"

    async def send(self, event: AlertEvent, config: dict[str, Any]) -> None:
        url = str(config.get("target", ""))
        last = ""
        async with httpx.AsyncClient(timeout=WEBHOOK_TIMEOUT_S) as client:
            for _ in range(WEBHOOK_ATTEMPTS):
                try:
                    r = await client.post(url, json=event.to_dict())
                except httpx.HTTPError as e:
                    last = f"o webhook não respondeu: {type(e).__name__}"
                    continue
                if 200 <= r.status_code < 300:
                    return
                last = f"o webhook respondeu {r.status_code}"
        raise AlertSendError(last)
