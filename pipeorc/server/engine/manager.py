"""Run manager + escalonador de DAG (ADR-0010).

Um run por vez por `_execute_run`; vários runs em paralelo até `max_parallel_runs`; tarefas em paralelo até
`max_parallel_tasks`. Toda transição de estado é persistida e publicada no bus. Código do usuário só roda
pelos executores, nunca aqui.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from pipeorc.i18n import t
from pipeorc.ir import PipelineIR, Task
from pipeorc.server.config import Settings
from pipeorc.server.engine.params import ParamError, resolve_params
from pipeorc.server.engine.states import RunState, TaskState
from pipeorc.server.events.bus import EventBus
from pipeorc.server.executors.base import AttemptContext, AttemptResult, Executor
from pipeorc.server.storage import repo
from pipeorc.server.storage.models import Attempt, PipelineVersion, Run, TaskRun, utcnow

log = logging.getLogger("pipeorc.engine")


class RunManager:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        bus: EventBus,
        executors: dict[str, Executor],
    ):
        self.settings = settings
        self.session_factory = session_factory
        self.bus = bus
        self.executors = executors
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._run_sem = asyncio.Semaphore(settings.max_parallel_runs)
        self._task_sem = asyncio.Semaphore(settings.max_parallel_tasks)
        self._workers: list[asyncio.Task[None]] = []
        self._active: dict[str, asyncio.Task[None]] = {}
        self._stopping = False
        self._loop: asyncio.AbstractEventLoop | None = None

    # ------------------------------------------------------------------ ciclo de vida
    async def start(self) -> None:
        self._stopping = False
        self._loop = asyncio.get_running_loop()
        self._workers = [asyncio.create_task(self._dispatch_loop(), name="pipeorc-dispatch")]

    async def stop(self) -> None:
        self._stopping = True
        for w in self._workers:
            w.cancel()
        for task in list(self._active.values()):
            task.cancel()
        await asyncio.gather(*self._workers, *self._active.values(), return_exceptions=True)

    def submit(self, run_id: str) -> None:
        """Pode ser chamado de threads da API; a fila pertence ao loop do servidor."""
        if self._loop is None:
            self._queue.put_nowait(run_id)
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self._loop:
            self._queue.put_nowait(run_id)
        else:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, run_id)

    async def _dispatch_loop(self) -> None:
        while True:
            run_id = await self._queue.get()
            await self._run_sem.acquire()
            task = asyncio.create_task(self._guarded(run_id), name=f"pipeorc-run-{run_id[:8]}")
            self._active[run_id] = task

    async def _guarded(self, run_id: str) -> None:
        try:
            await self._execute_run(run_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("falha inesperada no run %s", run_id)
            with self._session() as s:
                run = repo.get_run(s, run_id)
                if run is not None and run.state not in ("SUCCESS", "FAILED", "CANCELLED"):
                    repo.set_run_state(
                        s, run, RunState.FAILED, error="erro interno do engine; veja server.log"
                    )
                    self._publish_run(run)
        finally:
            self._active.pop(run_id, None)
            self._run_sem.release()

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

    # ------------------------------------------------------------------ execução de um run
    async def _execute_run(self, run_id: str) -> None:
        with self._session() as s:
            run = repo.get_run(s, run_id)
            if run is None:
                return
            version = s.get(PipelineVersion, run.pipeline_version_id)
            assert version is not None
            ir = repo.load_ir(version)
            run_params = json.loads(run.params_json or "{}")
            repo.set_run_state(s, run, RunState.RUNNING)
            s.commit()
            self._publish_run(run)
            task_runs = {tr.task_id: tr for tr in run.task_runs}

        tasks: dict[str, Task] = {tk.id: tk for tk in ir.tasks}
        states: dict[str, TaskState] = {tid: TaskState.PENDING for tid in tasks}
        running: dict[str, asyncio.Task[tuple[str, TaskState, str | None]]] = {}
        run_dir = self.settings.runs_dir / run_id

        def deps(tid: str) -> set[str]:
            return ir.dependencies(tid)

        def mark_skipped(tid: str, dep: str, dep_state: TaskState) -> None:
            states[tid] = TaskState.SKIPPED
            with self._session() as s2:
                tr = repo.get_task_run(s2, run_id, tid)
                assert tr is not None
                tr.state = TaskState.SKIPPED
                tr.error = t("engine.skipped_dependency", dep=dep, state=dep_state)
                s2.commit()
                run2 = repo.get_run(s2, run_id)
                assert run2 is not None
                self._publish_task(run2, tr)

        while True:
            # propaga pulos até o ponto fixo: dependência terminal não-SUCCESS pula o dependente (transitivo)
            changed = True
            while changed:
                changed = False
                for tid in list(tasks):
                    if states[tid] != TaskState.PENDING:
                        continue
                    for d in deps(tid):
                        if states[d] in (TaskState.FAILED, TaskState.SKIPPED, TaskState.CANCELLED):
                            mark_skipped(tid, d, states[d])
                            changed = True
                            break
            ready = [
                tid
                for tid in tasks
                if states[tid] == TaskState.PENDING and all(states[d] == TaskState.SUCCESS for d in deps(tid))
            ]
            for tid in ready:
                states[tid] = TaskState.QUEUED
                running[tid] = asyncio.create_task(
                    self._execute_task(
                        run_id, ir, tasks[tid], run_params, run_dir, task_runs[tid].max_attempts
                    )
                )
            if not running:
                break
            done, _ = await asyncio.wait(set(running.values()), return_when=asyncio.FIRST_COMPLETED)
            for fut in done:
                tid, final_state, _err = fut.result()
                states[tid] = final_state
                running.pop(tid, None)

        with self._session() as s:
            run = repo.get_run(s, run_id)
            assert run is not None
            final = (
                RunState.SUCCESS
                if all(st == TaskState.SUCCESS for st in states.values())
                else RunState.FAILED
            )
            error = None
            if final == RunState.FAILED:
                failed = sorted(tid for tid, st in states.items() if st == TaskState.FAILED)
                error = f"tarefa(s) com falha: {', '.join(failed)}" if failed else "run interrompido"
            repo.set_run_state(s, run, final, error=error)
            s.commit()
            self._publish_run(run)

    # ------------------------------------------------------------------ uma tarefa (com tentativas)
    async def _execute_task(
        self,
        run_id: str,
        ir: PipelineIR,
        task: Task,
        run_params: dict[str, Any],
        run_dir: Path,
        max_attempts: int,
    ) -> tuple[str, TaskState, str | None]:
        async with self._task_sem:
            last_error: str | None = None
            for number in range(1, max_attempts + 1):
                state, last_error = await self._execute_attempt(run_id, ir, task, run_params, run_dir, number)
                if state == TaskState.SUCCESS:
                    return task.id, TaskState.SUCCESS, None
                if number < max_attempts:
                    self._set_task_state(run_id, task.id, TaskState.RETRY_WAIT, number, last_error)
                    await asyncio.sleep(min(2 ** (number - 1), 30))
            self._set_task_state(run_id, task.id, TaskState.FAILED, max_attempts, last_error)
            return task.id, TaskState.FAILED, last_error

    def _set_task_state(
        self, run_id: str, task_id: str, state: TaskState, attempt: int, error: str | None
    ) -> None:
        with self._session() as s:
            tr = repo.get_task_run(s, run_id, task_id)
            assert tr is not None
            tr.state = state
            tr.current_attempt = attempt
            tr.error = error
            s.commit()
            run = repo.get_run(s, run_id)
            assert run is not None
            self._publish_task(run, tr)

    async def _execute_attempt(
        self, run_id: str, ir: PipelineIR, task: Task, run_params: dict[str, Any], run_dir: Path, number: int
    ) -> tuple[TaskState, str | None]:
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
            s.commit()
            run = repo.get_run(s, run_id)
            assert run is not None
            self._publish_task(run, tr)
            self._publish_attempt(run, tr, att)
            att_id = att.id

        # prepara task.json / inputs.json
        error: str | None = None
        project_dir = (
            Path(task.code.path).parent if task.code is not None and task.code.kind == "module" else None
        )
        try:
            if executor is None:
                raise ParamError(
                    t("api.run.executor_unavailable", kind=task.executor.kind, reason="não configurado")
                )
            params = resolve_params(task.params, ir.pipeline.params, run_params)
            inputs = self._collect_inputs(run_id, task)
            task_json = {
                "task_id": task.id,
                "attempt": number,
                "code": task.code.model_dump(mode="json") if task.code is not None else None,
                "params": params,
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

        assert executor is not None
        log_file = log_path.open("a", encoding="utf-8")
        loop = asyncio.get_running_loop()

        async def on_log(line: str) -> None:
            stamp = datetime.now().isoformat(timespec="milliseconds")
            await loop.run_in_executor(None, log_file.write, f"{stamp} {line}\n")
            log_file.flush()
            self.bus.publish("log", run_id=run_id, task_id=task.id, attempt=number, line=line, ts=stamp)

        self._set_attempt_running(run_id, task.id, att_id)
        env = dict(task.executor.env) if task.executor.kind == "docker" else {}
        ctx = AttemptContext(
            run_id=run_id,
            task_id=task.id,
            attempt=number,
            workdir=workdir,
            run_dir=run_dir,
            project_dir=project_dir,
            timeout_s=task.timeout_s,
            env=env,
            executor_spec=task.executor.model_dump(mode="json"),
        )
        try:
            result: AttemptResult = await executor.run(ctx, on_log)
        finally:
            log_file.close()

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

        if result.timed_out:
            error = t("engine.timeout", seconds=task.timeout_s)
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
            if state == TaskState.SUCCESS:
                tr.state = TaskState.SUCCESS
                tr.error = None
            s.commit()
            run = repo.get_run(s, run_id)
            assert run is not None
            self._publish_attempt(run, tr, att)
            if state == TaskState.SUCCESS:
                self._publish_task(run, tr)
        if state == TaskState.SUCCESS and not self.settings.keep_failed_workdirs:
            shutil.rmtree(Path(att.workdir) / "artifacts", ignore_errors=True)
