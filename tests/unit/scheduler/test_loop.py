"""Laço do agendador com relógio simulado (S2-02 a S2-05)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from pipeorc.config import load_settings
from pipeorc.server.events.bus import EventBus
from pipeorc.server.scheduler.loop import Scheduler
from pipeorc.server.services import schedules as service
from pipeorc.server.storage import repo
from pipeorc.server.storage.db import make_engine, make_session_factory, run_migrations
from pipeorc.server.storage.models import Run, Schedule
from tests.helpers.builder import PipelineBuilder

T0 = datetime(2026, 11, 25, 5, 0)  # criado às 05:00 UTC; cron diário às 06:00 UTC


class FakeManager:
    def __init__(self) -> None:
        self.submitted: list[str] = []

    def submit(self, run_id: str) -> None:
        self.submitted.append(run_id)


@pytest.fixture
def env(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 's.db').as_posix()}")
    run_migrations(engine)
    factory = make_session_factory(engine)
    settings = load_settings(tmp_path / "home")
    bus = EventBus()
    manager = FakeManager()
    with factory() as s:
        _, project = repo.ensure_defaults(s)
        ir = PipelineBuilder("diaria").add_block("a", "step", "def a():\n    return 1\n").to_ir()
        pipe, _, _ = repo.register_pipeline(s, project.id, ir)
        s.commit()
        pipe_id = pipe.id
    yield factory, settings, bus, manager, pipe_id
    engine.dispose()


def _schedule(factory, pipe_id, **kw) -> str:
    with factory() as s:
        project = repo.default_project(s)
        pipe = repo.get_pipeline(s, project.id, pipe_id)
        sch = service.create(
            s, pipe, cron_expr=kw.pop("cron", "0 6 * * *"), timezone=kw.pop("tz", "UTC"), now=T0, **kw
        )
        s.commit()
        return sch.id


def _sch(factory, sid) -> Schedule:
    with factory() as s:
        sch = s.get(Schedule, sid)
        s.expunge(sch)
        return sch


def _runs(factory) -> list[Run]:
    with factory() as s:
        rows = list(s.query(Run).order_by(Run.created_at))
        for r in rows:
            s.expunge(r)
        return rows


def _events(bus: EventBus, kind: str) -> list[dict]:
    return [e.payload for e in bus.replay_since(0, lambda e: e.kind == kind)]


def test_fires_on_time_within_one_tick(env):
    factory, settings, bus, manager, pipe_id = env
    sid = _schedule(factory, pipe_id)
    sched = Scheduler(settings, factory, bus, manager)
    assert sched.tick(datetime(2026, 11, 25, 5, 59, 50)) == []
    created = sched.tick(datetime(2026, 11, 25, 6, 0, 14))  # um tique depois do horário
    assert len(created) == 1 and manager.submitted == created
    run = _runs(factory)[0]
    assert run.trigger == "schedule" and run.state == "PENDING"
    sch = _sch(factory, sid)
    assert sch.last_fire_at == datetime(2026, 11, 25, 6, 0)
    assert sch.next_fire_at == datetime(2026, 11, 26, 6, 0)
    assert sched.tick(datetime(2026, 11, 25, 6, 0, 29)) == []  # não dispara de novo
    assert _events(bus, "schedule.fired")[0]["run_id"] == created[0]


@pytest.mark.parametrize(
    "policy, expected_runs",
    [("skip", 0), ("run_once", 1), ("run_all", 3)],
)
def test_missed_fires_policies(env, policy, expected_runs):
    """Servidor desligado do dia 25 ao dia 28 (4 disparos perdidos); religado às 09:00 do dia 28."""
    factory, settings, bus, manager, pipe_id = env
    sid = _schedule(factory, pipe_id, missed_policy=policy, max_catchup=3)
    sched = Scheduler(settings, factory, bus, manager)
    created = sched.tick(datetime(2026, 11, 28, 9, 0))
    assert len(created) == expected_runs
    missed = _events(bus, "schedule.missed")
    assert missed and missed[0]["missed"] == 4 and missed[0]["policy"] == policy
    assert _sch(factory, sid).next_fire_at == datetime(2026, 11, 29, 6, 0)
    if policy == "run_all":
        assert _sch(factory, sid).last_fire_at == datetime(2026, 11, 28, 6, 0)


def test_missed_plus_on_time(env):
    """Religado às 06:00:20 do dia 28: o disparo desse dia está no horário; os 3 anteriores estão perdidos."""
    factory, settings, bus, manager, pipe_id = env
    _schedule(factory, pipe_id, missed_policy="run_once")
    sched = Scheduler(settings, factory, bus, manager)
    assert len(sched.tick(datetime(2026, 11, 28, 6, 0, 20))) == 1  # run_once não duplica o do horário
    factory2 = factory
    sid2 = _schedule(factory2, pipe_id, missed_policy="run_all", overlap_policy="queue")
    created = sched.tick(datetime(2026, 11, 28, 6, 0, 30))
    assert len(created) == 4  # 3 recuperações + 1 no horário (o do run_once acima já havia disparado)
    assert _sch(factory, sid2).next_fire_at == datetime(2026, 11, 29, 6, 0)


def test_overlap_skip_and_queue(env):
    factory, settings, bus, manager, pipe_id = env
    skip_id = _schedule(factory, pipe_id, overlap_policy="skip")
    sched = Scheduler(settings, factory, bus, manager)
    with factory() as s:  # um run da pipeline ainda em execução
        project = repo.default_project(s)
        pipe = repo.get_pipeline(s, project.id, pipe_id)
        run = repo.create_run(s, pipe, repo.latest_version(pipe), {}, trigger="manual")
        run.state = "RUNNING"
        s.commit()
    assert sched.tick(datetime(2026, 11, 25, 6, 0, 5)) == []
    sch = _sch(factory, skip_id)
    assert sch.skipped_count == 1 and sch.last_skipped_at == datetime(2026, 11, 25, 6, 0, 5)
    assert _events(bus, "schedule.skipped")[0]["reason"] == "overlap"

    with factory() as s:
        s.get(Schedule, skip_id).overlap_policy = "queue"
        s.commit()
    assert len(sched.tick(datetime(2026, 11, 26, 6, 0, 5))) == 1  # enfileira mesmo com o anterior rodando


def test_disabled_never_fires_and_reenable_counts_from_now(env):
    factory, settings, bus, manager, pipe_id = env
    sid = _schedule(factory, pipe_id, enabled=False)
    sched = Scheduler(settings, factory, bus, manager)
    assert _sch(factory, sid).next_fire_at is None
    assert sched.tick(datetime(2026, 12, 1, 6, 0, 5)) == []
    with factory() as s:
        service.update(s, s.get(Schedule, sid), {"enabled": True}, now=datetime(2026, 12, 1, 7, 0))
        s.commit()
    assert _sch(factory, sid).next_fire_at == datetime(2026, 12, 2, 6, 0)  # não recupera o período desligado


def test_timezone_fire(env):
    factory, settings, bus, manager, pipe_id = env
    sid = _schedule(factory, pipe_id, tz="America/Sao_Paulo")
    assert _sch(factory, sid).next_fire_at == datetime(2026, 11, 25, 9, 0)  # 06:00 em SP
    sched = Scheduler(settings, factory, bus, manager)
    assert len(sched.tick(datetime(2026, 11, 25, 9, 0, 1))) == 1


def test_sync_from_definition(env):
    factory, settings, bus, manager, pipe_id = env
    manual_id = _schedule(factory, pipe_id, cron="*/5 * * * *")
    with factory() as s:
        project = repo.default_project(s)
        pipe = repo.get_pipeline(s, project.id, pipe_id)
        ir1 = PipelineBuilder("diaria", schedule="0 7 * * *").add_block("a", "step", "def a(): pass").to_ir()
        sch = service.sync_from_definition(s, pipe, ir1)
        s.commit()
        def_id = sch.id
        assert sch.source == "definition" and sch.enabled and sch.cron == "0 7 * * *"

        pipe = repo.get_pipeline(s, project.id, pipe_id)
        service.update(s, s.get(Schedule, def_id), {"enabled": False})
        ir2 = PipelineBuilder("diaria", schedule="0 8 * * *").add_block("a", "step", "def a(): pass").to_ir()
        service.sync_from_definition(s, pipe, ir2)
        s.commit()
        assert s.get(Schedule, def_id).cron == "0 8 * * *"
        assert s.get(Schedule, def_id).enabled is False  # a escolha da pessoa é mantida

        service.update(s, s.get(Schedule, def_id), {"enabled": True})
        pipe = repo.get_pipeline(s, project.id, pipe_id)
        ir3 = PipelineBuilder("diaria").add_block("a", "step", "def a(): pass").to_ir()
        service.sync_from_definition(s, pipe, ir3)
        s.commit()
        assert s.get(Schedule, def_id).enabled is False  # schedule= removido do código
        assert s.get(Schedule, manual_id).cron == "*/5 * * * *"  # manual nunca é tocado
        assert s.get(Schedule, manual_id).enabled is True


def test_invalid_schedule_in_db_is_disabled_not_crashing(env):
    factory, settings, bus, manager, pipe_id = env
    sid = _schedule(factory, pipe_id)
    with factory() as s:
        s.get(Schedule, sid).timezone = "Marte/Olimpo"
        s.commit()
    sched = Scheduler(settings, factory, bus, manager)
    assert sched.tick(T0 + timedelta(hours=1, seconds=5)) == []
    assert _sch(factory, sid).enabled is False
