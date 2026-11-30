"""Laço do agendador (ADR-0010, S2-03 a S2-05).

`tick(now)` é síncrono e recebe o relógio de fora: os testes avançam o tempo sem esperar.

Regras de um tique para cada agendamento vencido:
- disparo "no horário": aconteceu há no máximo `grace` (2 tiques, mínimo 60 s) → cria um run;
- disparos "perdidos" (servidor desligado, máquina dormindo): aplica `missed_policy`
  `skip` (padrão, ignora), `run_once` (um run de recuperação), `run_all` (um por disparo, até `max_catchup`);
- sobreposição: se a pipeline já tem runs ativos no limite (`max_parallel_runs`), o disparo no horário é
  pulado (`overlap_policy = skip`, padrão, com evento) ou enfileirado (`queue`). Runs de recuperação
  sempre entram na fila.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy.orm import Session, sessionmaker

from pipeorc.server.config import Settings
from pipeorc.server.events.bus import EventBus
from pipeorc.server.scheduler import cron
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Schedule, utcnow

log = logging.getLogger("pipeorc.scheduler")
RETENTION_EVERY = timedelta(hours=1)


class Submitter(Protocol):
    def submit(self, run_id: str) -> None: ...


class Scheduler:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        bus: EventBus,
        manager: Submitter,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.settings = settings
        self.session_factory = session_factory
        self.bus = bus
        self.manager = manager
        self.clock = clock
        self.grace = timedelta(seconds=max(60.0, 2 * settings.scheduler_tick_s))
        self._task: asyncio.Task[None] | None = None
        self._last_retention: datetime | None = None

    # ------------------------------------------------------------------ ciclo de vida
    async def start(self) -> None:
        self._task = asyncio.create_task(self._loop(), name="pipeorc-scheduler")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def _loop(self) -> None:
        while True:
            try:
                self.tick()
                self._maybe_retention()
            except Exception:  # noqa: BLE001 - o laço não pode morrer
                log.exception("falha no tique do agendador")
            await asyncio.sleep(self.settings.scheduler_tick_s)

    def _maybe_retention(self) -> None:
        if not (self.settings.retention_days or self.settings.retention_max_runs):
            return
        now = self.clock()
        if self._last_retention is not None and now - self._last_retention < RETENTION_EVERY:
            return
        from pipeorc.server.services.retention import prune

        with self.session_factory() as s:
            result = prune(
                s,
                self.settings,
                days=self.settings.retention_days,
                keep=self.settings.retention_max_runs,
                dry_run=False,
                now=now,
            )
            s.commit()
        self._last_retention = now
        if result.count:
            log.info("retenção: %d run(s) removido(s)", result.count)

    # ------------------------------------------------------------------ tique
    def tick(self, now: datetime | None = None) -> list[str]:
        now = now or self.clock()
        created: list[tuple[str, str, str]] = []  # (run_id, schedule_id, pipeline_id)
        with self.session_factory() as s:
            for sch in repo.due_schedules(s, now):
                try:
                    created += [(rid, sch.id, sch.pipeline_id) for rid in self._process(s, sch, now)]
                except cron.ScheduleError as e:
                    log.error("agendamento %s inválido (%s); desabilitado", sch.id, e)
                    sch.enabled = False
                    sch.next_fire_at = None
                s.commit()
        for run_id, schedule_id, pipeline_id in created:
            self.bus.publish("run.state", run_id=run_id, pipeline_id=pipeline_id, state="PENDING")
            self.bus.publish(
                "schedule.fired", schedule_id=schedule_id, pipeline_id=pipeline_id, run_id=run_id
            )
            self.manager.submit(run_id)
        return [rid for rid, _, _ in created]

    def _process(self, s: Session, sch: Schedule, now: datetime) -> list[str]:
        assert sch.next_fire_at is not None
        fires, total = cron.fires_between(
            sch.cron, sch.timezone, sch.next_fire_at, now, cap=max(1, sch.max_catchup)
        )
        on_time = [f for f in fires if now - f <= self.grace]
        missed_total = total - len(on_time)
        missed = [f for f in fires if now - f > self.grace]

        plan: list[tuple[datetime, bool]] = []  # (horário, é recuperação?)
        if missed_total:
            if sch.missed_policy == "run_once" and not on_time:
                plan.append((missed[-1], True))
            elif sch.missed_policy == "run_all":
                plan += [(f, True) for f in missed[-sch.max_catchup :]]
            self.bus.publish(
                "schedule.missed",
                schedule_id=sch.id,
                pipeline_id=sch.pipeline_id,
                missed=missed_total,
                policy=sch.missed_policy,
                recovered=len(plan),
            )
        if on_time:
            plan.append((on_time[-1], False))

        pipe = sch.pipeline
        version = repo.latest_version(pipe)
        run_ids: list[str] = []
        if version is not None:
            for fire_at, catchup in plan:
                if not catchup and sch.overlap_policy == "skip":
                    if repo.count_active_runs(s, pipe.id) >= max(1, pipe.max_parallel_runs):
                        sch.last_skipped_at = now
                        sch.skipped_count += 1
                        self.bus.publish(
                            "schedule.skipped",
                            schedule_id=sch.id,
                            pipeline_id=pipe.id,
                            fire_at=repo.iso(fire_at),
                            reason="overlap",
                        )
                        continue
                run = repo.create_run(s, pipe, version, {}, trigger="schedule")
                run_ids.append(run.id)
                sch.last_fire_at = fire_at
        sch.next_fire_at = cron.next_after(sch.cron, sch.timezone, now)
        return run_ids
