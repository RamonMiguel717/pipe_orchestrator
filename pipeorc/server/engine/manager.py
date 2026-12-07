"""Run manager + escalonador de DAG (ADR-0010).

Admissão: runs entram numa fila FIFO e começam quando há vaga global (`max_parallel_runs` da configuração) e
vaga na pipeline (`Pipeline.max_parallel_runs`, padrão 1). Dentro de um run, as tarefas começam quando as
dependências terminam em SUCCESS, até `max_parallel_tasks` no total.

Parada de um run: cancelamento (pessoa) ou tempo limite do run (configuração). Tentativas em andamento são
interrompidas pelo executor; nada novo é despachado. Toda transição é persistida e publicada no bus.
Código do usuário só roda pelos executores, nunca aqui.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from pipeorc.i18n import t
from pipeorc.ir import PipelineIR, Task
from pipeorc.server.config import Settings
from pipeorc.server.engine.params import ParamError, mask, resolve, secret_refs
from pipeorc.server.engine.states import RunState, TaskState
from pipeorc.server.events.bus import EventBus
from pipeorc.server.executors.base import AttemptContext, AttemptResult, Executor
from pipeorc.server.secrets import Vault, VaultError
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Attempt, Pipeline, PipelineVersion, Run, TaskRun, utcnow

log = logging.getLogger("pipeorc.engine")

STOP_CANCEL = "cancel"
STOP_RUN_TIMEOUT = "run_timeout"
STOP_SHUTDOWN = "shutdown"


@dataclass
class ActiveRun:
    run_id: str
    pipeline_id: str
    task: asyncio.Task[None] | None = None
    stop_reason: str | None = None
    stop_event: asyncio.Event = field(default_factory=asyncio.Event)
    attempts: dict[str, tuple[Executor, str]] = field(default_factory=dict)


class RunManager:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        bus: EventBus,
        executors: dict[str, Executor],
        vault: Vault | None = None,
    ):
        self.settings = settings
        self.session_factory = session_factory
        self.bus = bus
        self.executors = executors
        self.vault = vault or Vault(settings.secret_key_path)
        self._pending: list[str] = []
        self._active: dict[str, ActiveRun] = {}
        self._task_sem = asyncio.Semaphore(settings.max_parallel_tasks)
        self._wake: asyncio.Event | None = None
        self._dispatcher: asyncio.Task[None] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    # ------------------------------------------------------------------ ciclo de vida
    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        self._dispatcher = asyncio.create_task(self._dispatch_loop(), name="pipeorc-dispatch")
        if self._pending:
            self._wake.set()

    async def stop(self) -> None:
        """Encerramento: não despacha mais nada e mata os processos das tentativas em andamento.

        Os runs interrompidos ficam RUNNING no banco e viram FAILED (server_restart) na próxima partida.
        """
        for active in list(self._active.values()):
            await self._stop(active, STOP_SHUTDOWN)
        tasks = [a.task for a in self._active.values() if a.task is not None]
        if self._dispatcher is not None:
            self._dispatcher.cancel()
            tasks.append(self._dispatcher)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    @property
    def active_run_ids(self) -> list[str]:
        return list(self._active)

    @property
    def pending_run_ids(self) -> list[str]:
        return list(self._pending)

    def submit(self, run_id: str) -> None:
        """Pode ser chamado de threads da API; a fila pertence ao loop do servidor."""
        if self._loop is None:
            self._enqueue(run_id)
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self._loop:
            self._enqueue(run_id)
        else:
            self._loop.call_soon_threadsafe(self._enqueue, run_id)

    def _enqueue(self, run_id: str) -> None:
        if run_id in self._pending or run_id in self._active:
            return
        self._pending.append(run_id)
        if self._wake is not None:
            self._wake.set()

    async def _dispatch_loop(self) -> None:
        assert self._wake is not None
        while True:
            await self._wake.wait()
            self._wake.clear()
            try:
                self._admit()
            except Exception:  # noqa: BLE001 - o despachante não pode morrer
                log.exception("falha ao admitir runs")

    def _admit(self) -> None:
        if not self._pending:
            return
        waiting: list[str] = []
        with self._session() as s:
            for run_id in self._pending:
                if len(self._active) >= self.settings.max_parallel_runs:
                    waiting.append(run_id)
                    continue
                run = s.get(Run, run_id)
                if run is None or run.state != RunState.PENDING:
                    continue
                pipe = s.get(Pipeline, run.pipeline_id)
                limit = max(1, pipe.max_parallel_runs if pipe is not None else 1)
                same = sum(1 for a in self._active.values() if a.pipeline_id == run.pipeline_id)
                if same >= limit:
                    waiting.append(run_id)
                    continue
                active = ActiveRun(run_id=run_id, pipeline_id=run.pipeline_id)
                self._active[run_id] = active
                active.task = asyncio.create_task(self._guarded(active), name=f"pipeorc-run-{run_id[:8]}")
        self._pending = waiting

    async def _guarded(self, active: ActiveRun) -> None:
        try:
            await self._execute_run(active)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("falha inesperada no run %s", active.run_id)
            with self._session() as s:
                run = repo.get_run(s, active.run_id)
                if run is not None and run.state not in repo.TERMINAL_RUN_STATES:
                    repo.set_run_state(s, run, RunState.FAILED, error=t("engine.internal_error"))
                    s.commit()
                    self._publish_run(run)
        finally:
            self._active.pop(active.run_id, None)
            if self._wake is not None:
                self._wake.set()

    # ------------------------------------------------------------------ cancelamento
    async def cancel(self, run_id: str) -> str:
        """Pede o cancelamento.

        Devolve 'cancelled' (estava na fila), 'requested' (em execução) ou 'not_active'.
        """
        if run_id in self._pending:
            self._pending.remove(run_id)
            self._finalize_cancelled_pending(run_id)
            return "cancelled"
        active = self._active.get(run_id)
        if active is not None:
            await self._stop(active, STOP_CANCEL)
            return "requested"
        return "not_active"

    def cancel_orphan_pending(self, run_id: str) -> None:
        """Run PENDING que não está na fila deste processo (ex.: antes do reenvio na partida)."""
        self._finalize_cancelled_pending(run_id)

    def _finalize_cancelled_pending(self, run_id: str) -> None:
        with self._session() as s:
            run = repo.get_run(s, run_id)
            if run is None or run.state in repo.TERMINAL_RUN_STATES:
                return
            for tr in run.task_runs:
                if tr.state not in (TaskState.SUCCESS, TaskState.FAILED, TaskState.SKIPPED):
                    tr.state = TaskState.CANCELLED
                    tr.error = t("engine.cancelled")
            repo.set_run_state(s, run, RunState.CANCELLED, error=t("engine.cancelled"))
            s.commit()
            for tr in run.task_runs:
                self._publish_task(run, tr)
            self._publish_run(run)

    async def _stop(self, active: ActiveRun, reason: str) -> None:
        if active.stop_reason is None:
            active.stop_reason = reason
            active.stop_event.set()
        for executor, key in list(active.attempts.values()):
            try:
                await executor.cancel(key)
            except Exception:  # noqa: BLE001 - interromper é melhor esforço
                log.exception("falha ao interromper a tentativa %s", key)

    # ------------------------------------------------------------------ utilidades
    def _session(self) -> Session:
        return self.session_factory()

    def _publish_run(self, run: Run) -> None:
        self.bus.publish(
            "run.state",
            run_id=run.id,
            pipeline_id=run.pipeline_id,
            state=run.state,
            started_at=repo.iso(run.started_at),
            finished_at=repo.iso(run.finished_at),
            error=run.error,
        )

    def _publish_task(self, run: Run, tr: TaskRun) -> None:
        self.bus.publish(
            "task.state",
            run_id=run.id,
            pipeline_id=run.pipeline_id,
            task_id=tr.task_id,
            state=tr.state,
            attempt=tr.current_attempt,
            error=tr.error,
        )

    def _publish_attempt(self, run: Run, tr: TaskRun, att: Attempt) -> None:
        self.bus.publish(
            "attempt.state",
            run_id=run.id,
            task_id=tr.task_id,
            attempt=att.number,
            state=att.state,
            exit_code=att.exit_code,
            error=att.error,
        )

    def _load_secrets(self, s: Session, names: set[str]) -> tuple[dict[str, str], list[str]]:
        project = repo.default_project(s)
        values: dict[str, str] = {}
        missing: list[str] = []
        for name in sorted(names):
            secret = repo.get_secret(s, project.id, name)
            if secret is None:
                missing.append(name)
                continue
            values[name] = self.vault.decrypt(secret.ciphertext)
        return values, missing

    async def _executors_error(self, ir: PipelineIR) -> str | None:
        for kind in sorted({tk.executor.kind for tk in ir.tasks}):
            executor = self.executors.get(kind)
            if executor is None:
                return t("engine.executor_missing", kind=kind)
            try:
                health = await executor.health()
            except Exception as e:  # noqa: BLE001 - diagnóstico nunca derruba o engine
                return t("engine.executor_unavailable", kind=kind, reason=str(e))
            if health.status != "ready":
                return t("engine.executor_unavailable", kind=kind, reason=health.message)
        return None

    @staticmethod
    def _code_error(ir: PipelineIR) -> str | None:
        """O run não começa se o arquivo da pipeline sumiu (pasta movida, renomeada ou apagada)."""
        missing = sorted(
            {
                tk.code.path
                for tk in ir.tasks
                if tk.code is not None and tk.code.kind == "module" and not Path(tk.code.path).is_file()
            }
        )
        if not missing:
            return None
        return t("engine.code_missing_start", reason=t("engine.code_missing", path=", ".join(missing)))

    def _stopped_task_state(self, active: ActiveRun) -> tuple[TaskState, str]:
        if active.stop_reason == STOP_CANCEL:
            return TaskState.CANCELLED, t("engine.cancelled")
        if active.stop_reason == STOP_SHUTDOWN:
            return TaskState.SKIPPED, t("engine.shutdown")
        return TaskState.SKIPPED, t("engine.run_timeout", seconds=self.settings.run_timeout_s)

    # ------------------------------------------------------------------ execução de um run
    async def _execute_run(self, active: ActiveRun) -> None:
        run_id = active.run_id
        with self._session() as s:
            run = repo.get_run(s, run_id)
            if run is None:
                return
            version = s.get(PipelineVersion, run.pipeline_version_id)
            assert version is not None
            ir = repo.load_ir(version)
            run_params = json.loads(run.params_json or "{}")
            task_runs = {tr.task_id: tr for tr in run.task_runs}
            # segredos: todos precisam existir antes de o run começar (S2-14)
            needed: set[str] = set()
            for tk in ir.tasks:
                needed |= secret_refs(tk)
            # executores: um passo Docker com o Docker parado falha o run antes de começar (S1-11)
            start_error = self._code_error(ir) or await self._executors_error(ir)
            secrets: dict[str, str] = {}
            if start_error is None:
                try:
                    secrets, missing = self._load_secrets(s, needed)
                except VaultError as e:
                    start_error = str(e)
                else:
                    start_error = t("engine.secrets_missing", names=", ".join(missing)) if missing else None
            if start_error is not None:
                # P-1: o motivo completo fica uma vez, no run; cada passo diz só que o run não começou
                for tr in run.task_runs:
                    tr.state = TaskState.SKIPPED
                    tr.error = t("engine.not_started")
                repo.set_run_state(s, run, RunState.FAILED, error=start_error)
                s.commit()
                for tr in run.task_runs:
                    self._publish_task(run, tr)
                self._publish_run(run)
                return
            repo.set_run_state(s, run, RunState.RUNNING)
            s.commit()
            self._publish_run(run)

        tasks: dict[str, Task] = {tk.id: tk for tk in ir.tasks}
        states: dict[str, TaskState] = {tid: TaskState.PENDING for tid in tasks}
        running: dict[str, asyncio.Task[tuple[str, TaskState, str | None]]] = {}
        run_dir = self.settings.runs_dir / run_id
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.settings.run_timeout_s if self.settings.run_timeout_s else None

        def set_task_terminal(tid: str, state: TaskState, error: str) -> None:
            states[tid] = state
            with self._session() as s2:
                tr = repo.get_task_run(s2, run_id, tid)
                assert tr is not None
                tr.state = state
                tr.error = error
                s2.commit()
                run2 = repo.get_run(s2, run_id)
                assert run2 is not None
                self._publish_task(run2, tr)

        while True:
            if active.stop_event.is_set():
                stopped_state, reason = self._stopped_task_state(active)
                for tid in tasks:
                    if states[tid] == TaskState.PENDING:
                        set_task_terminal(tid, stopped_state, reason)
            else:
                # propaga pulos até o ponto fixo: dependência terminal não-SUCCESS pula o dependente
                changed = True
                while changed:
                    changed = False
                    for tid in tasks:
                        if states[tid] != TaskState.PENDING:
                            continue
                        for d in ir.dependencies(tid):
                            if states[d] in (TaskState.FAILED, TaskState.SKIPPED, TaskState.CANCELLED):
                                set_task_terminal(
                                    tid,
                                    TaskState.SKIPPED,
                                    t("engine.skipped_dependency", dep=d, state=states[d]),
                                )
                                changed = True
                                break
                ready = [
                    tid
                    for tid in tasks
                    if states[tid] == TaskState.PENDING
                    and all(states[d] == TaskState.SUCCESS for d in ir.dependencies(tid))
                ]
                for tid in ready:
                    states[tid] = TaskState.QUEUED
                    running[tid] = asyncio.create_task(
                        self._execute_task(
                            active, ir, tasks[tid], run_params, run_dir, task_runs[tid].max_attempts, secrets
                        )
                    )
            if not running:
                break

            waiters: set[asyncio.Future[Any]] = set(running.values())
            stop_waiter: asyncio.Task[bool] | None = None
            if not active.stop_event.is_set():
                stop_waiter = asyncio.create_task(active.stop_event.wait())
                waiters.add(stop_waiter)
            timeout = max(0.0, deadline - loop.time()) if deadline is not None and stop_waiter else None
            await asyncio.wait(waiters, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
            if stop_waiter is not None and not stop_waiter.done():
                stop_waiter.cancel()
            if deadline is not None and loop.time() >= deadline and not active.stop_event.is_set():
                await self._stop(active, STOP_RUN_TIMEOUT)
            for tid, fut in list(running.items()):
                if fut.done():
                    _tid, final_state, _err = fut.result()
                    states[tid] = final_state
                    running.pop(tid)

        with self._session() as s:
            run = repo.get_run(s, run_id)
            assert run is not None
            run_error: str | None = None
            if active.stop_reason == STOP_CANCEL:
                final = RunState.CANCELLED
                run_error = t("engine.cancelled")
            elif active.stop_reason == STOP_RUN_TIMEOUT:
                final = RunState.FAILED
                run_error = t("engine.run_timeout", seconds=self.settings.run_timeout_s)
            elif active.stop_reason == STOP_SHUTDOWN:
                final = RunState.FAILED
                run_error = t("engine.shutdown")
            elif all(st == TaskState.SUCCESS for st in states.values()):
                final = RunState.SUCCESS
            else:
                final = RunState.FAILED
                failed = sorted(tid for tid, st in states.items() if st == TaskState.FAILED)
                run_error = (
                    t("engine.tasks_failed", tasks=", ".join(failed)) if failed else t("engine.interrupted")
                )
            repo.set_run_state(s, run, final, error=run_error)
            s.commit()
            self._publish_run(run)

    # ------------------------------------------------------------------ uma tarefa (com tentativas)
    async def _execute_task(
        self,
        active: ActiveRun,
        ir: PipelineIR,
        task: Task,
        run_params: dict[str, Any],
        run_dir: Path,
        max_attempts: int,
        secrets: dict[str, str],
    ) -> tuple[str, TaskState, str | None]:
        async with self._task_sem:
            if active.stop_event.is_set():
                state, reason = self._stopped_task_state(active)
                self._set_task_state(active.run_id, task.id, state, 0, reason)
                return task.id, state, reason
            last_error: str | None = None
            attempts_done = 0
            for number in range(1, max_attempts + 1):
                attempts_done = number
                state, last_error = await self._execute_attempt(
                    active, ir, task, run_params, run_dir, number, secrets
                )
                if state in (TaskState.SUCCESS, TaskState.CANCELLED):
                    return task.id, state, last_error
                if active.stop_event.is_set() or number == max_attempts:
                    break
                self._set_task_state(active.run_id, task.id, TaskState.RETRY_WAIT, number, last_error)
                backoff = min(
                    self.settings.retry_backoff_base_s * 2 ** (number - 1), self.settings.retry_backoff_max_s
                )
                try:
                    await asyncio.wait_for(active.stop_event.wait(), timeout=backoff)
                except TimeoutError:
                    pass
                if active.stop_event.is_set():
                    state, reason = self._stopped_task_state(active)
                    if state == TaskState.CANCELLED:
                        self._set_task_state(active.run_id, task.id, state, number, reason)
                        return task.id, state, reason
                    last_error = reason
                    break
            self._set_task_state(active.run_id, task.id, TaskState.FAILED, attempts_done, last_error)
            return task.id, TaskState.FAILED, last_error

    def _set_task_state(
        self, run_id: str, task_id: str, state: TaskState, attempt: int, error: str | None
    ) -> None:
        with self._session() as s:
            tr = repo.get_task_run(s, run_id, task_id)
            assert tr is not None
            tr.state = state
            if attempt:
                tr.current_attempt = attempt
            tr.error = error
            s.commit()
            run = repo.get_run(s, run_id)
            assert run is not None
            self._publish_task(run, tr)

    async def _execute_attempt(
        self,
        active: ActiveRun,
        ir: PipelineIR,
        task: Task,
        run_params: dict[str, Any],
        run_dir: Path,
        number: int,
        secrets: dict[str, str],
    ) -> tuple[TaskState, str | None]:
        run_id = active.run_id
        workdir = run_dir / task.id / f"attempt-{number}"
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "artifacts").mkdir(exist_ok=True)
        log_path = workdir / "log.txt"
        executor = self.executors.get(task.executor.kind)

        with self._session() as s:
            tr = repo.get_task_run(s, run_id, task.id)
            assert tr is not None
            att = Attempt(
                task_run_id=tr.id,
                number=number,
                state=TaskState.QUEUED,
                executor_kind=task.executor.kind,
                workdir=str(workdir),
                log_path=str(log_path),
            )
            s.add(att)
            tr.state = TaskState.QUEUED
            tr.current_attempt = number
            tr.error = None  # o erro da tentativa anterior fica na própria tentativa
            s.commit()
            run = repo.get_run(s, run_id)
            assert run is not None
            self._publish_task(run, tr)
            self._publish_attempt(run, tr, att)
            att_id = att.id

        # prepara task.json / inputs.json — segredos só como marcador (S2-12)
        error: str | None = None
        project_dir = (
            Path(task.code.path).parent if task.code is not None and task.code.kind == "module" else None
        )
        resolved = None
        try:
            if executor is None:
                raise ParamError(
                    t("api.run.executor_unavailable", kind=task.executor.kind, reason="não configurado")
                )
            if task.code is not None and task.code.kind == "module" and not Path(task.code.path).is_file():
                # o arquivo sumiu depois de o run começar (a checagem de início cobre o caso comum)
                raise ParamError(t("engine.code_missing", path=task.code.path))
            resolved = resolve(task, ir.pipeline.params, run_params, secrets)
            inputs = self._collect_inputs(run_id, task)
            task_json = {
                "task_id": task.id,
                "attempt": number,
                "code": task.code.model_dump(mode="json") if task.code is not None else None,
                "params": resolved.params,
                "project_dir": str(project_dir) if project_dir else None,
                "run_dir": str(run_dir),
                "timeout_s": task.timeout_s,
            }
            (workdir / "task.json").write_text(
                json.dumps(task_json, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (workdir / "inputs.json").write_text(json.dumps(inputs, ensure_ascii=False), encoding="utf-8")
        except (ParamError, OSError) as e:
            error = str(e)

        if error is not None:
            self._finish_attempt(run_id, task.id, att_id, TaskState.FAILED, None, error, None)
            return TaskState.FAILED, error

        if active.stop_event.is_set():
            state, reason = self._stopped_task_state(active)
            state = TaskState.CANCELLED if state == TaskState.CANCELLED else TaskState.FAILED
            self._finish_attempt(run_id, task.id, att_id, state, None, reason, None)
            return state, reason

        assert executor is not None and resolved is not None
        secret_values = resolved.secret_values
        log_file = log_path.open("a", encoding="utf-8")
        loop = asyncio.get_running_loop()

        async def on_log(line: str, ts: datetime | None = None) -> None:
            line = mask(line, secret_values)
            stamp = (ts or datetime.now()).isoformat(timespec="milliseconds")
            await loop.run_in_executor(None, log_file.write, f"{stamp} {line}\n")
            log_file.flush()
            self.bus.publish("log", run_id=run_id, task_id=task.id, attempt=number, line=line, ts=stamp)

        def on_event(kind: str, **payload: Any) -> None:
            self.bus.publish(kind, run_id=run_id, task_id=task.id, attempt=number, **payload)

        self._set_attempt_running(run_id, task.id, att_id)
        ctx = AttemptContext(
            run_id=run_id,
            task_id=task.id,
            attempt=number,
            workdir=workdir,
            run_dir=run_dir,
            project_dir=project_dir,
            timeout_s=task.timeout_s,
            env=resolved.env,
            executor_spec=task.executor.model_dump(mode="json"),
            task_type=task.type,
            on_event=on_event,
        )
        active.attempts[task.id] = (executor, ctx.attempt_key)
        try:
            result: AttemptResult = await executor.run(ctx, on_log)
        finally:
            active.attempts.pop(task.id, None)
            log_file.close()

        if active.stop_reason == STOP_CANCEL and not result.ok:
            reason = t("engine.cancelled")
            self._finish_attempt(run_id, task.id, att_id, TaskState.CANCELLED, result.exit_code, reason, None)
            return TaskState.CANCELLED, reason

        outputs: Any = None
        if result.ok:
            out_path = workdir / "outputs.json"
            if out_path.exists():
                try:
                    outputs = json.loads(out_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    outputs = None
            self._finish_attempt(run_id, task.id, att_id, TaskState.SUCCESS, result.exit_code, None, outputs)
            return TaskState.SUCCESS, None

        if active.stop_reason == STOP_RUN_TIMEOUT:
            error = t("engine.run_timeout", seconds=self.settings.run_timeout_s)
        elif active.stop_reason == STOP_SHUTDOWN:
            error = t("engine.shutdown")
        elif result.timed_out:
            error = t("engine.timeout", seconds=task.timeout_s)
        elif result.error:
            error = result.error
        elif result.exit_code == 2:
            error = t("engine.protocol_error")
        else:
            error = t("engine.exit_code", code=result.exit_code)
        self._finish_attempt(run_id, task.id, att_id, TaskState.FAILED, result.exit_code, error, None)
        return TaskState.FAILED, error

    def _collect_inputs(self, run_id: str, task: Task) -> dict[str, Any]:
        """Saídas das tarefas a montante por parâmetro, lidas do outputs.json da tentativa bem-sucedida."""
        inputs: dict[str, Any] = {}
        if not task.inputs:
            return inputs
        with self._session() as s:
            for param, dep in task.inputs.items():
                tr = repo.get_task_run(s, run_id, dep)
                att = next((a for a in reversed(tr.attempts) if a.state == "SUCCESS"), None) if tr else None
                if att is None or att.outputs_json is None:
                    inputs[param] = None
                    continue
                inputs[param] = json.loads(att.outputs_json)
        return inputs

    def _set_attempt_running(self, run_id: str, task_id: str, att_id: str) -> None:
        with self._session() as s:
            att = s.get(Attempt, att_id)
            tr = repo.get_task_run(s, run_id, task_id)
            assert att is not None and tr is not None
            att.state = TaskState.RUNNING
            att.started_at = utcnow()
            tr.state = TaskState.RUNNING
            s.commit()
            run = repo.get_run(s, run_id)
            assert run is not None
            self._publish_task(run, tr)
            self._publish_attempt(run, tr, att)

    def _finish_attempt(
        self,
        run_id: str,
        task_id: str,
        att_id: str,
        state: TaskState,
        exit_code: int | None,
        error: str | None,
        outputs: Any,
    ) -> None:
        with self._session() as s:
            att = s.get(Attempt, att_id)
            tr = repo.get_task_run(s, run_id, task_id)
            assert att is not None and tr is not None
            att.state = state
            att.finished_at = utcnow()
            att.exit_code = exit_code
            att.error = error
            att.outputs_json = json.dumps(outputs, ensure_ascii=False) if outputs is not None else None
            if state in (TaskState.SUCCESS, TaskState.CANCELLED):
                tr.state = state
                tr.error = error
            s.commit()
            run = repo.get_run(s, run_id)
            assert run is not None
            self._publish_attempt(run, tr, att)
            if state in (TaskState.SUCCESS, TaskState.CANCELLED):
                self._publish_task(run, tr)
