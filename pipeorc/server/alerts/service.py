"""Alertas de falha: regra por pipeline, envio fora do run e registro de cada envio (S4-02, S4-03)."""

from __future__ import annotations

import inspect
import logging
import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from pipeorc.plugins.protocols import AlertEvent
from pipeorc.server.alerts.channels import AlertSendError, EmailChannel, WebhookChannel
from pipeorc.server.config import Settings
from pipeorc.server.engine.states import RunState, TaskState
from pipeorc.server.secrets import Vault, VaultError
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import AlertDelivery, AlertRule, Pipeline, PipelineVersion, Run

log = logging.getLogger("pipeorc.alerts")

LOG_TAIL_LINES = 40
LOG_TAIL_BYTES = 4096
SECRET_REF_RE = re.compile(r"\$\{secret:([A-Za-z_][A-Za-z0-9_]*)\}")


def log_tail(path: str | None) -> str:
    """Últimas 40 linhas do log, até 4 KB (os logs já saem com segredos mascarados)."""
    if not path:
        return ""
    p = Path(path)
    if not p.is_file():
        return ""
    with p.open("rb") as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - LOG_TAIL_BYTES * 2))
        data = fh.read().decode("utf-8", "replace")
    tail = "\n".join(data.splitlines()[-LOG_TAIL_LINES:])
    encoded = tail.encode("utf-8")
    if len(encoded) > LOG_TAIL_BYTES:
        tail = encoded[-LOG_TAIL_BYTES:].decode("utf-8", "ignore")
    return tail


class AlertService:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        vault: Vault,
        plugin_channels: dict[str, Any] | None = None,
    ):
        self.settings = settings
        self.session_factory = session_factory
        self.vault = vault
        self.channels: dict[str, Any] = {
            "email": EmailChannel(settings),
            "webhook": WebhookChannel(),
            **(plugin_channels or {}),
        }

    # ------------------------------------------------------------------ regras
    def check_rule(self, channel: str, target: str) -> str | None:
        """Mensagem de erro para uma regra inválida, ou None."""
        ch = self.channels.get(channel)
        if ch is None:
            return f"canal desconhecido: '{channel}'. Disponíveis: {', '.join(sorted(self.channels))}"
        if not target.strip():
            return "informe o destino do alerta"
        checker = getattr(ch, "check_target", None)
        return checker(target.strip()) if callable(checker) else None

    def _resolve(self, s: Session, text: str) -> str:
        """`${secret:nome}` vira o valor do cofre (destino do webhook e senha do SMTP)."""
        project = repo.default_project(s)

        def value(m: re.Match[str]) -> str:
            secret = repo.get_secret(s, project.id, m.group(1))
            if secret is None:
                raise AlertSendError(
                    f"o segredo '{m.group(1)}' não existe; crie com: pipeorc secrets set {m.group(1)}"
                )
            try:
                return self.vault.decrypt(secret.ciphertext)
            except VaultError as e:
                raise AlertSendError(str(e)) from e

        return SECRET_REF_RE.sub(value, text)

    # ------------------------------------------------------------------ evento
    def build_event(self, s: Session, run: Run, *, test: bool = False) -> AlertEvent:
        pipe = s.get(Pipeline, run.pipeline_id)
        version = s.get(PipelineVersion, run.pipeline_version_id)
        failed = [tr for tr in run.task_runs if tr.state == TaskState.FAILED]
        first = min(
            failed,
            key=lambda tr: (
                tr.attempts[-1].finished_at if tr.attempts and tr.attempts[-1].finished_at else run.created_at
            ),
            default=None,
        )
        last_attempt = first.attempts[-1] if first is not None and first.attempts else None
        return AlertEvent(
            pipeline=pipe.name if pipe else "?",
            version=version.number if version else 0,
            run_id=run.id,
            state=run.state,
            failed_task=first.task_id if first is not None else None,
            error=(last_attempt.error if last_attempt is not None and last_attempt.error else None)
            or run.error,
            log_tail=log_tail(last_attempt.log_path if last_attempt is not None else None),
            url=f"{self.settings.link_base_url}/runs/{run.id}",
            started_at=repo.iso(run.started_at),
            finished_at=repo.iso(run.finished_at),
            trigger=run.trigger,
            test=test,
        )

    def test_event(self, pipe: Pipeline) -> AlertEvent:
        return AlertEvent(
            pipeline=pipe.name,
            version=0,
            run_id="teste",
            state="FAILED",
            failed_task=None,
            error=None,
            log_tail="",
            url=f"{self.settings.link_base_url}/pipelines/{pipe.name}",
            started_at=None,
            finished_at=None,
            trigger="teste",
            test=True,
        )

    # ------------------------------------------------------------------ envio
    async def on_run_end(self, run_id: str) -> None:
        """Gancho de fim de run: só run em FAILED alerta (DoR-11)."""
        with self.session_factory() as s:
            run = repo.get_run(s, run_id)
            if run is None or run.state != RunState.FAILED:
                return
            rules = s.scalars(
                select(AlertRule).where(AlertRule.pipeline_id == run.pipeline_id, AlertRule.enabled.is_(True))
            ).all()
            if not rules:
                return
            event = self.build_event(s, run)
            plan = [(r.id, r.channel, r.target) for r in rules]
        for rule_id, channel, target in plan:
            await self.deliver(rule_id, channel, target, event, run_id)

    async def deliver(
        self, rule_id: str | None, channel: str, target: str, event: AlertEvent, run_id: str | None
    ) -> AlertDelivery:
        error: str | None = None
        try:
            ch = self.channels.get(channel)
            if ch is None:
                raise AlertSendError(f"o canal '{channel}' não está disponível neste servidor")
            with self.session_factory() as s:
                config = {"target": self._resolve(s, target)}
                if channel == "email" and self.settings.smtp_password:
                    config["smtp_password"] = self._resolve(s, self.settings.smtp_password)
            out = ch.send(event, config)
            if inspect.isawaitable(out):
                await out
        except AlertSendError as e:
            error = str(e)
        except Exception as e:  # noqa: BLE001 - erro de canal (inclusive de plugin) vira registro, nunca exceção
            error = f"{type(e).__name__}: {e}"
        if error is not None:
            log.warning("alerta %s para a regra %s falhou: %s", channel, rule_id, error)
        with self.session_factory() as s:
            delivery = AlertDelivery(
                rule_id=rule_id,
                run_id=run_id,
                channel=channel,
                target=target,  # como configurado: um ${secret:x} continua escondido
                status="failed" if error else "sent",
                error=error,
            )
            s.add(delivery)
            s.commit()
            s.refresh(delivery)
            s.expunge(delivery)
        return delivery
