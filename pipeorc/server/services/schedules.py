"""Agendamentos: criação, edição e sincronização com o `schedule=` da definição (S2-01, S2-02).

Decisão S2-02 (registrada na nota de implementação): um `schedule=` na tag `@pipeline` cria o agendamento
**habilitado** — quem escreveu o cron no código quis agendar. Uma nova versão com outro cron atualiza esse
agendamento (sem mexer no habilitado/desabilitado escolhido pela pessoa); uma versão sem `schedule=` o
desabilita. Agendamentos criados à mão (API, CLI, interface) nunca são alterados pelo registro.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from pipeorc.ir import PipelineIR
from pipeorc.server.scheduler import cron
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Pipeline, Schedule, utcnow


def create(
    session: Session,
    pipeline: Pipeline,
    *,
    cron_expr: str,
    timezone: str = cron.LOCAL_TZ,
    enabled: bool = True,
    missed_policy: str = "skip",
    overlap_policy: str = "skip",
    max_catchup: int = 10,
    source: str = "manual",
    now: datetime | None = None,
) -> Schedule:
    cron.validate(cron_expr, timezone, missed_policy, overlap_policy)
    now = now or utcnow()
    sch = Schedule(
        pipeline_id=pipeline.id,
        cron=cron_expr,
        timezone=timezone,
        enabled=enabled,
        source=source,
        missed_policy=missed_policy,
        overlap_policy=overlap_policy,
        max_catchup=max(1, max_catchup),
        skipped_count=0,
        next_fire_at=cron.next_after(cron_expr, timezone, now) if enabled else None,
    )
    pipeline.schedules.append(sch)  # mantém a coleção carregada coerente na mesma sessão
    session.flush()
    return sch


def update(session: Session, sch: Schedule, changes: dict[str, Any], now: datetime | None = None) -> Schedule:
    now = now or utcnow()
    new = {
        "cron": changes.get("cron", sch.cron),
        "timezone": changes.get("timezone", sch.timezone),
        "missed_policy": changes.get("missed_policy", sch.missed_policy),
        "overlap_policy": changes.get("overlap_policy", sch.overlap_policy),
    }
    cron.validate(new["cron"], new["timezone"], new["missed_policy"], new["overlap_policy"])
    timing_changed = new["cron"] != sch.cron or new["timezone"] != sch.timezone
    for k, v in new.items():
        setattr(sch, k, v)
    if "max_catchup" in changes and changes["max_catchup"] is not None:
        sch.max_catchup = max(1, int(changes["max_catchup"]))
    was_enabled = sch.enabled
    if "enabled" in changes and changes["enabled"] is not None:
        sch.enabled = bool(changes["enabled"])
    if not sch.enabled:
        sch.next_fire_at = None
    elif timing_changed or not was_enabled or sch.next_fire_at is None:
        # reabilitar não recupera o período desabilitado: conta a partir de agora
        sch.next_fire_at = cron.next_after(sch.cron, sch.timezone, now)
    sch.updated_at = now
    session.flush()
    return sch


def sync_from_definition(session: Session, pipeline: Pipeline, ir: PipelineIR) -> Schedule | None:
    """Aplica o `schedule=` da versão registrada ao agendamento de origem 'definition'."""
    current = repo.definition_schedule(pipeline)
    wanted = ir.pipeline.schedule.cron if ir.pipeline.schedule else None
    if wanted is None:
        if current is not None and current.enabled:
            update(session, current, {"enabled": False})
        return current
    if current is None:
        return create(session, pipeline, cron_expr=wanted, source="definition")
    if current.cron != wanted:
        update(session, current, {"cron": wanted})
    return current


def preview(cron_expr: str, timezone: str, now: datetime | None = None, count: int = 3) -> list[datetime]:
    cron.validate(cron_expr, timezone)
    return cron.upcoming(cron_expr, timezone, now or utcnow(), count)
