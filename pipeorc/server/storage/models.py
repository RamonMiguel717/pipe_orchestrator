"""Entidades (arquitetura §4). Timestamps em UTC naive; a API serializa com sufixo Z."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def new_id() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Principal(Base):
    __tablename__ = "principals"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20), default="user")  # user | service
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ApiToken(Base):
    __tablename__ = "api_tokens"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    principal_id: Mapped[str] = mapped_column(ForeignKey("principals.id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    label: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Pipeline(Base):
    __tablename__ = "pipelines"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_pipeline_project_name"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    source_kind: Mapped[str] = mapped_column(String(20))  # tags | builder
    max_parallel_runs: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    versions: Mapped[list[PipelineVersion]] = relationship(
        back_populates="pipeline", cascade="all, delete-orphan", order_by="PipelineVersion.number"
    )
    schedules: Mapped[list[Schedule]] = relationship(
        back_populates="pipeline", cascade="all, delete-orphan", order_by="Schedule.created_at"
    )


class Schedule(Base):
    """Agendamento cron de uma pipeline (ADR-0010). Horários guardados em UTC sem fuso."""

    __tablename__ = "schedules"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    pipeline_id: Mapped[str] = mapped_column(ForeignKey("pipelines.id"), index=True)
    cron: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default="local")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(20), default="manual")  # definition | manual
    missed_policy: Mapped[str] = mapped_column(String(20), default="skip")  # skip | run_once | run_all
    max_catchup: Mapped[int] = mapped_column(Integer, default=10)
    overlap_policy: Mapped[str] = mapped_column(String(20), default="skip")  # skip | queue
    next_fire_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    last_fire_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_skipped_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    pipeline: Mapped[Pipeline] = relationship(back_populates="schedules")


class Secret(Base):
    """Segredo cifrado com Fernet; o valor nunca sai pela API (B12)."""

    __tablename__ = "secrets"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_secret_project_name"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    ciphertext: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class PipelineVersion(Base):
    __tablename__ = "pipeline_versions"
    __table_args__ = (
        UniqueConstraint("pipeline_id", "number", name="uq_version_number"),
        UniqueConstraint("pipeline_id", "ir_hash", name="uq_version_hash"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    pipeline_id: Mapped[str] = mapped_column(ForeignKey("pipelines.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    ir_json: Mapped[str] = mapped_column(Text)
    ir_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    pipeline: Mapped[Pipeline] = relationship(back_populates="versions")


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    pipeline_id: Mapped[str] = mapped_column(ForeignKey("pipelines.id"), index=True)
    pipeline_version_id: Mapped[str] = mapped_column(ForeignKey("pipeline_versions.id"))
    state: Mapped[str] = mapped_column(String(20), index=True)
    trigger: Mapped[str] = mapped_column(String(20))  # manual | schedule | api | webhook | pipeline
    parent_run_id: Mapped[str | None] = mapped_column(String(32), nullable=True)  # gatilho after_pipeline
    params_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    task_runs: Mapped[list[TaskRun]] = relationship(back_populates="run", cascade="all, delete-orphan")


class TaskRun(Base):
    __tablename__ = "task_runs"
    __table_args__ = (UniqueConstraint("run_id", "task_id", name="uq_taskrun"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    task_id: Mapped[str] = mapped_column(String(200))
    task_type: Mapped[str] = mapped_column(String(20))
    state: Mapped[str] = mapped_column(String(20))
    current_attempt: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=1)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    branch_skipped: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")  # DoR-5
    next_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # RETRY_WAIT / WAITING
    run: Mapped[Run] = relationship(back_populates="task_runs")
    attempts: Mapped[list[Attempt]] = relationship(
        back_populates="task_run", cascade="all, delete-orphan", order_by="Attempt.number"
    )


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (UniqueConstraint("task_run_id", "number", name="uq_attempt_number"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    task_run_id: Mapped[str] = mapped_column(ForeignKey("task_runs.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(20))
    executor_kind: Mapped[str] = mapped_column(String(20))
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    workdir: Mapped[str] = mapped_column(Text)
    log_path: Mapped[str] = mapped_column(Text)
    outputs_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    checks: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # verificações do wait
    task_run: Mapped[TaskRun] = relationship(back_populates="attempts")


class AlertRule(Base):
    """Regra "alertar em falha" de uma pipeline (DoR-11). `target`: e-mail, URL ou ${secret:nome}."""

    __tablename__ = "alert_rules"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    pipeline_id: Mapped[str] = mapped_column(ForeignKey("pipelines.id"), index=True)
    channel: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AlertDelivery(Base):
    """Cada envio de alerta, com sucesso ou falha (DoR-12)."""

    __tablename__ = "alert_deliveries"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    rule_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    run_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(Text)  # como foi configurado (segredo continua como ${secret:x})
    status: Mapped[str] = mapped_column(String(20))  # sent | failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Trigger(Base):
    """Gatilho de uma pipeline: webhook de entrada ou "ao concluir outra pipeline" (DoR-13)."""

    __tablename__ = "triggers"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    pipeline_id: Mapped[str] = mapped_column(ForeignKey("pipelines.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # webhook | after_pipeline
    token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    upstream_pipeline_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    on: Mapped[str] = mapped_column(String(20), default="success")  # success | any
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
