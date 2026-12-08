"""Contratos de resposta/requisição da API v1."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from pipeorc.ir import PipelineIR
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import (
    AlertDelivery,
    AlertRule,
    Attempt,
    Pipeline,
    PipelineVersion,
    Run,
    TaskRun,
)


class VersionOut(BaseModel):
    number: int
    ir_hash: str
    created_at: str | None
    task_count: int


class PipelineOut(BaseModel):
    id: str
    name: str
    description: str
    source_kind: str
    created_at: str | None
    updated_at: str | None
    latest_version: int | None
    schedule: str | None = Field(None, description="cron do schedule= da definição (versão atual)")
    params: dict[str, Any] = Field(default_factory=dict)
    source_path: str | None = Field(None, description="arquivo .py de onde a versão atual foi registrada")
    max_parallel_runs: int = 1
    schedules_enabled: int = 0
    next_fire_at: str | None = Field(None, description="próximo disparo entre os agendamentos habilitados")

    @classmethod
    def from_model(cls, p: Pipeline) -> PipelineOut:
        latest = repo.latest_version(p)
        schedule = None
        params: dict[str, Any] = {}
        source_path = None
        if latest is not None:
            ir = repo.load_ir(latest)
            schedule = ir.pipeline.schedule.cron if ir.pipeline.schedule else None
            params = ir.pipeline.params
            source_path = ir.pipeline.source.path
        enabled = [s for s in p.schedules if s.enabled and s.next_fire_at is not None]
        next_fire = min((s.next_fire_at for s in enabled if s.next_fire_at), default=None)
        return cls(
            id=p.id,
            name=p.name,
            description=p.description,
            source_kind=p.source_kind,
            created_at=repo.iso(p.created_at),
            updated_at=repo.iso(p.updated_at),
            latest_version=latest.number if latest else None,
            schedule=schedule,
            params=params,
            source_path=source_path,
            max_parallel_runs=p.max_parallel_runs,
            schedules_enabled=len(enabled),
            next_fire_at=repo.iso(next_fire),
        )


class PipelinePatch(BaseModel):
    max_parallel_runs: int | None = Field(None, ge=1, le=100)


class ScheduleCreate(BaseModel):
    pipeline: str = Field(description="id ou nome da pipeline")
    cron: str = Field(description="expressão cron de 5 campos, ex.: '0 6 * * *'")
    timezone: str = Field("local", description="fuso IANA (ex.: America/Sao_Paulo) ou 'local'")
    enabled: bool = True
    missed_policy: Literal["skip", "run_once", "run_all"] = "skip"
    overlap_policy: Literal["skip", "queue"] = "skip"
    max_catchup: int = Field(10, ge=1, le=1000)


class SchedulePatch(BaseModel):
    cron: str | None = None
    timezone: str | None = None
    enabled: bool | None = None
    missed_policy: Literal["skip", "run_once", "run_all"] | None = None
    overlap_policy: Literal["skip", "queue"] | None = None
    max_catchup: int | None = Field(None, ge=1, le=1000)


class ScheduleOut(BaseModel):
    id: str
    pipeline_id: str
    pipeline_name: str
    cron: str
    timezone: str
    enabled: bool
    source: str
    missed_policy: str
    overlap_policy: str
    max_catchup: int
    next_fire_at: str | None
    last_fire_at: str | None
    last_skipped_at: str | None
    skipped_count: int
    upcoming: list[str] = Field(default_factory=list)
    created_at: str | None
    updated_at: str | None


class SchedulePreview(BaseModel):
    cron: str
    timezone: str
    upcoming: list[str]


class SecretSet(BaseModel):
    value: str = Field(min_length=1, max_length=65536)


class SecretOut(BaseModel):
    name: str
    created_at: str | None
    updated_at: str | None


class TokenCreate(BaseModel):
    label: str = Field("", max_length=200)


class TokenOut(BaseModel):
    id: str
    label: str
    created_at: str | None
    last_used_at: str | None
    revoked_at: str | None
    current: bool = False


class TokenCreated(TokenOut):
    token: str = Field(description="valor do token; exibido só nesta resposta")


class PruneRequest(BaseModel):
    days: int | None = Field(None, ge=1, description="remove runs terminados há mais de N dias")
    keep: int | None = Field(None, ge=0, description="mantém só os N runs mais recentes por pipeline")
    dry_run: bool = False


class PruneOut(BaseModel):
    count: int
    run_ids: list[str]
    freed_bytes: int
    dry_run: bool


class CancelOut(BaseModel):
    run_id: str
    result: Literal["cancelled", "requested"]
    state: str


def version_out(v: PipelineVersion) -> VersionOut:
    ir = repo.load_ir(v)
    return VersionOut(
        number=v.number, ir_hash=v.ir_hash, created_at=repo.iso(v.created_at), task_count=len(ir.tasks)
    )


class TaskSummary(BaseModel):
    id: str
    type: str
    inputs: dict[str, str]
    after: list[str]
    executor: str
    params: dict[str, Any]


class VersionDiff(BaseModel):
    added: list[str]
    removed: list[str]
    changed: list[str]


class VersionDiffOut(BaseModel):
    """Diferença entre duas versões de uma pipeline (S3-08)."""

    from_version: int
    to_version: int
    diff: VersionDiff


class TaskSourceOut(BaseModel):
    task_id: str
    source: str | None = None
    path: str | None = None
    line: int | None = Field(None, description="linha do arquivo onde a função começa")
    error: str | None = None


class VersionCodeOut(BaseModel):
    """Código de cada tarefa de uma versão, para mostrar em modo leitura (S3-10)."""

    tasks: list[TaskSourceOut]


class RegisterResult(BaseModel):
    pipeline: PipelineOut
    version: VersionOut
    created: bool
    tasks: list[TaskSummary]
    diff: VersionDiff | None = None
    schedule: ScheduleOut | None = Field(None, description="agendamento vindo do schedule= da definição")


class PortOut(BaseModel):
    name: str
    has_default: bool


class BlockPorts(BaseModel):
    task_id: str
    ports: list[PortOut] = Field(description="parâmetros da função do bloco, na ordem (portas de entrada)")


class ValidateResult(BaseModel):
    valid: bool = True
    message: str
    blocks: list[BlockPorts] = Field(default_factory=list, description="só os blocos com código inline")
    current_version: int | None = Field(
        None, description="versão atual da pipeline com esse nome, se existir"
    )
    would_change: bool = Field(True, description="salvar criaria uma versão nova")
    diff: VersionDiff | None = None


class RegisterFileIn(BaseModel):
    path: str = Field(min_length=1, max_length=4096, description="caminho completo de um .py ou de uma pasta")


class RegisteredFile(BaseModel):
    path: str
    warnings: list[str] = Field(default_factory=list)
    pipelines: list[RegisterResult]


class RegisterFileResult(BaseModel):
    files: list[RegisteredFile]


class RunCreate(BaseModel):
    pipeline: str = Field(description="id ou nome da pipeline")
    version: int | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    trigger: Literal["manual", "api"] = Field(
        "api", description="manual = disparado por uma pessoa (interface/CLI); api = integração"
    )


class AttemptOut(BaseModel):
    number: int
    state: str
    executor: str
    started_at: str | None
    finished_at: str | None
    exit_code: int | None
    error: str | None
    has_outputs: bool
    checks: int = Field(0, description="verificações do passo wait nesta tentativa")

    @classmethod
    def from_model(cls, a: Attempt) -> AttemptOut:
        return cls(
            number=a.number,
            state=a.state,
            executor=a.executor_kind,
            started_at=repo.iso(a.started_at),
            finished_at=repo.iso(a.finished_at),
            exit_code=a.exit_code,
            error=a.error,
            has_outputs=a.outputs_json is not None,
            checks=a.checks or 0,
        )


class TaskRunOut(BaseModel):
    task_id: str
    type: str
    state: str
    current_attempt: int
    max_attempts: int
    error: str | None
    attempts: list[AttemptOut]
    branch_skipped: bool = Field(False, description="pulado porque o branch escolheu outro ramo")
    next_attempt_at: str | None = Field(None, description="RETRY_WAIT: quando será a próxima tentativa")
    next_check_at: str | None = Field(None, description="WAITING: quando será a próxima verificação")

    @classmethod
    def from_model(cls, tr: TaskRun) -> TaskRunOut:
        return cls(
            branch_skipped=bool(tr.branch_skipped),
            next_attempt_at=repo.iso(tr.next_at) if tr.state == "RETRY_WAIT" else None,
            next_check_at=repo.iso(tr.next_at) if tr.state == "WAITING" else None,
            task_id=tr.task_id,
            type=tr.task_type,
            state=tr.state,
            current_attempt=tr.current_attempt,
            max_attempts=tr.max_attempts,
            error=tr.error,
            attempts=[AttemptOut.from_model(a) for a in tr.attempts],
        )


class RunOut(BaseModel):
    id: str
    pipeline_id: str
    pipeline_name: str
    version: int
    state: str
    trigger: str
    params: dict[str, Any]
    created_at: str | None
    started_at: str | None
    finished_at: str | None
    error: str | None
    parent_run_id: str | None = Field(None, description="run que disparou este (gatilho after_pipeline)")
    tasks: list[TaskRunOut] | None = None

    @classmethod
    def from_model(
        cls, r: Run, pipeline: Pipeline, version: PipelineVersion, with_tasks: bool = False
    ) -> RunOut:
        import json

        return cls(
            id=r.id,
            pipeline_id=r.pipeline_id,
            pipeline_name=pipeline.name,
            version=version.number,
            state=r.state,
            trigger=r.trigger,
            params=json.loads(r.params_json or "{}"),
            created_at=repo.iso(r.created_at),
            started_at=repo.iso(r.started_at),
            finished_at=repo.iso(r.finished_at),
            error=r.error,
            parent_run_id=r.parent_run_id,
            tasks=[TaskRunOut.from_model(tr) for tr in sorted(r.task_runs, key=lambda x: x.task_id)]
            if with_tasks
            else None,
        )


class RunPage(BaseModel):
    items: list[RunOut]
    next_cursor: str | None = None


class ExecutorInfo(BaseModel):
    kind: str
    status: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class PluginInfoOut(BaseModel):
    name: str
    group: str = Field(description="action_types | executors | connectors | alerts")
    package: str
    version: str
    state: str = Field(description="ok | recusado | erro")
    message: str = ""


class ActionTypeOut(BaseModel):
    """Tipo de ação para a paleta do construtor (DoR-8). Os do núcleo vêm sem os textos e o ícone, que a
    interface já tem; os de plugin vêm completos."""

    name: str
    plugin: str | None = None  # pacote do plugin; None = tipo do núcleo
    label: str | None = None
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    code_template: str | None = None


class ServerInfo(BaseModel):
    name: str = "pipeorc"
    version: str
    data_dir: str
    executors: list[ExecutorInfo]
    plugins: list[PluginInfoOut] = Field(default_factory=list)
    ir_version: str


class UpdateInfo(BaseModel):
    available: bool
    reason: str = Field("", description="por que não está disponível")
    repo: str | None = None
    ui: bool = Field(False, description="a atualização também refaz a interface (há Node e pasta web)")


class MaintenanceOut(BaseModel):
    action: str
    state: str = Field(description="running | done | failed")
    step: str = ""
    message: str = ""
    notes: list[str] = Field(default_factory=list)
    started_at: str | None = None
    finished_at: str | None = None
    log: str | None = Field(None, description="fim do registro da operação; só em /system/maintenance")


class SystemOut(BaseModel):
    version: str
    boot_id: str = Field(description="muda a cada partida do servidor")
    pid: int
    started_at: str
    url: str
    data_dir: str
    python: str
    local_python: str
    active_runs: int
    pending_runs: int
    controllable: bool = Field(description="aceita parar, reiniciar e atualizar pela API")
    ui_built: bool
    update: UpdateInfo
    maintenance: MaintenanceOut | None = None


class SystemActionOut(BaseModel):
    action: str
    boot_id: str


class DoctorRow(BaseModel):
    name: str
    status: str = Field(description="ok | warn | error")
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class DoctorOut(BaseModel):
    rows: list[DoctorRow]
    orphans: int = Field(0, description="contêineres do pipeorc sem run ativo")


class DoctorCleanOut(BaseModel):
    removed: int


def ir_task_summaries(ir: PipelineIR) -> list[TaskSummary]:
    return [
        TaskSummary(
            id=t.id, type=t.type, inputs=t.inputs, after=t.after, executor=t.executor.kind, params=t.params
        )
        for t in ir.tasks
    ]


# ---------------------------------------------------------------- alertas (Sprint 4)
class AlertChannelOut(BaseModel):
    name: str
    plugin: str | None = None


class AlertRuleIn(BaseModel):
    channel: str = Field(description="email | webhook | canal de plugin")
    target: str = Field(description="e-mail(s) separados por vírgula, URL ou ${secret:nome}")
    enabled: bool = True


class AlertRuleOut(BaseModel):
    id: str
    channel: str
    target: str
    enabled: bool
    created_at: str | None

    @classmethod
    def from_model(cls, r: AlertRule) -> AlertRuleOut:
        return cls(
            id=r.id, channel=r.channel, target=r.target, enabled=r.enabled, created_at=repo.iso(r.created_at)
        )


class AlertDeliveryOut(BaseModel):
    id: str
    rule_id: str | None
    run_id: str | None
    channel: str
    target: str
    status: str = Field(description="sent | failed")
    error: str | None
    created_at: str | None

    @classmethod
    def from_model(cls, d: AlertDelivery) -> AlertDeliveryOut:
        return cls(
            id=d.id,
            rule_id=d.rule_id,
            run_id=d.run_id,
            channel=d.channel,
            target=d.target,
            status=d.status,
            error=d.error,
            created_at=repo.iso(d.created_at),
        )


# ---------------------------------------------------------------- gatilhos (Sprint 4)
class TriggerIn(BaseModel):
    kind: Literal["webhook", "after_pipeline"]
    upstream: str | None = Field(None, description="after_pipeline: nome da pipeline de origem")
    on: Literal["success", "any"] = Field(
        "success", description="after_pipeline: só sucesso ou qualquer término"
    )


class TriggerOut(BaseModel):
    id: str
    kind: str
    upstream: str | None = None
    on: str
    enabled: bool
    created_at: str | None
    path: str | None = Field(None, description="webhook: caminho com o token escondido")
    token: str | None = Field(None, description="webhook: o token, só na criação; guarde-o")


class HookOut(BaseModel):
    run_id: str
    pipeline: str


class MetricsOut(BaseModel):
    pipeline: str
    pipeline_id: str
    last: int = Field(description="quantos runs terminados entraram no cálculo")
    success: int
    failed: int
    cancelled: int
    success_rate: float | None = Field(description="sucesso ÷ (sucesso + falha); None sem runs")
    p50_s: float | None
    p95_s: float | None
    queued: int
    running: int
    last_run_id: str | None = None
    last_run_state: str | None = None
    last_run_at: str | None = None


class FailedRunOut(BaseModel):
    id: str
    pipeline: str
    error: str | None
    finished_at: str | None


class OverviewOut(BaseModel):
    pipelines: list[MetricsOut]
    recent_failures: list[FailedRunOut]
