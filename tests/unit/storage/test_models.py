"""S0-26 — SQLite em WAL, migração inicial, entidades e padrões."""

from __future__ import annotations

from sqlalchemy import inspect, text

from pipeorc.server.storage import repo
from pipeorc.server.storage.db import make_engine, make_session_factory, run_migrations
from pipeorc.server.storage.models import Base
from tests.helpers.builder import build_etl_vendas_by_blocks


def test_migrations_create_tables_and_wal(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'x.db').as_posix()}")
    run_migrations(engine)
    tables = set(inspect(engine).get_table_names())
    assert {
        "principals",
        "api_tokens",
        "projects",
        "pipelines",
        "pipeline_versions",
        "runs",
        "task_runs",
        "attempts",
        "schedules",
        "secrets",
        "alert_rules",
        "alert_deliveries",
        "triggers",
    } <= tables
    # as migrações criam todas as colunas dos modelos (Sprint 4: migração 0003)
    insp = inspect(engine)
    for table in Base.metadata.sorted_tables:
        cols = {c["name"] for c in insp.get_columns(table.name)}
        assert {c.name for c in table.columns} <= cols, table.name
    with engine.connect() as conn:
        assert conn.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0003"
    run_migrations(engine)  # idempotente
    engine.dispose()


def test_register_and_run_entities(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'y.db').as_posix()}")
    run_migrations(engine)
    with make_session_factory(engine)() as s:
        principal, project = repo.ensure_defaults(s)
        assert principal.kind == "user"
        ir = build_etl_vendas_by_blocks()
        pipe, v1, created = repo.register_pipeline(s, project.id, ir)
        assert created and v1.number == 1 and pipe.source_kind == "builder"
        _, v1b, created2 = repo.register_pipeline(s, project.id, ir)
        assert not created2 and v1b.id == v1.id
        run = repo.create_run(s, pipe, v1, {"tabela": "x"}, trigger="manual")
        assert run.state == "PENDING" and len(run.task_runs) == 6
        tr = {t.task_id: t for t in run.task_runs}
        assert tr["extrair_vendas"].max_attempts == 3 and tr["validar"].task_type == "test"
        s.commit()
        got = repo.get_run(s, run.id)
        assert got is not None and got.task_runs[0].attempts == []
        rows, cursor = repo.list_runs(s, project_id=project.id, limit=10)
        assert [r.id for r in rows] == [run.id] and cursor is None
    engine.dispose()


def test_upgrade_from_0001_keeps_data(tmp_path):
    """Banco criado na Sprint 0 (0001) sobe para 0002 sem perder dados; limite por pipeline vira 1."""
    from alembic import command

    from pipeorc.server.storage.db import alembic_config

    engine = make_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    command.upgrade(alembic_config(engine), "0001")
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO projects (id, name, created_at) VALUES ('p1', 'default', '2026-11-23')")
        )
        conn.execute(
            text(
                "INSERT INTO pipelines "
                "(id, project_id, name, description, source_kind, created_at, updated_at) "
                "VALUES ('x1', 'p1', 'antiga', '', 'tags', '2026-11-23', '2026-11-23')"
            )
        )
    run_migrations(engine)
    with engine.connect() as conn:
        row = conn.execute(text("SELECT name, max_parallel_runs FROM pipelines")).one()
        assert tuple(row) == ("antiga", 1)
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0003"
    engine.dispose()
