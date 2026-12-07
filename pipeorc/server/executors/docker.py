"""Executor Docker (ADR-0009, Sprint 1): uma tentativa = um contêiner, com o runner montado.

Montagens de um passo com código Python (`step`, `extract`, ...):
  diretório da tentativa  -> /work            (rw)  task.json, inputs.json, outputs.json, artifacts/
  diretório do run        -> /pipeorc/run     (ro)  artefatos das tarefas a montante
  pacote `pipeorc`        -> /opt/pipeorc/pipeorc (ro), com PYTHONPATH=/opt/pipeorc
  projeto do usuário      -> /work/project    (ro)  só quando `code.kind = module`
O tipo `container` (ADR-0004) não usa o runner: roda `params.command` com /work montado.

Variáveis do contêiner: só o `env` da IR, os segredos da tarefa e as do protocolo (S1-06). O ambiente do
servidor nunca é repassado. O SDK do Docker é síncrono: toda chamada roda numa thread.
"""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any

from pipeorc.doctor import (
    LABEL_ATTEMPT,
    LABEL_HOME,
    LABEL_MANAGED,
    LABEL_RUN,
    LABEL_TASK,
    home_label,
)
from pipeorc.i18n import t
from pipeorc.server.executors.base import AttemptContext, AttemptResult, ExecutorHealth, OnLog
from pipeorc.server.executors.local import package_parent

log = logging.getLogger("pipeorc.executor.docker")


WORK = "/work"
PROJECT = "/work/project"
RUN_DIR = "/pipeorc/run"
PKG_ROOT = "/opt/pipeorc"

EXIT_INFRA = -1  # o passo nem chegou a rodar (imagem, criação, conexão)
HEALTH_TTL_S = 3.0
PULL_EVENT_INTERVAL_S = 0.5
CLOCK_TOLERANCE_S = 2.0  # diferença aceita entre o relógio do Docker e o da máquina


def split_docker_timestamp(raw: bytes) -> tuple[datetime | None, bytes]:
    """Separa o horário que o Docker põe na frente da linha (`logs(timestamps=True)`, RFC 3339 em UTC).

    Devolve o horário em hora local sem fuso (o formato dos logs do pipeorc) e o texto da linha.
    """
    head, sep, rest = raw.partition(b" ")
    if not sep or not head.endswith(b"Z") or b"T" not in head:
        return None, raw
    try:
        whole, _, frac = head[:-1].decode("ascii").partition(".")
        moment = datetime.strptime(whole, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)
        if frac:
            moment = moment.replace(microsecond=int(frac[:6].ljust(6, "0")))
    except (UnicodeDecodeError, ValueError):
        return None, raw
    return moment.astimezone().replace(tzinfo=None), rest


def line_time(written: datetime | None, started_at: datetime, last: datetime, now: datetime) -> datetime:
    """S1-05: horário de uma linha do contêiner.

    Vale o horário em que a linha foi escrita, informado pelo Docker: as linhas escritas antes de o leitor
    de logs se conectar chegam juntas e, pela hora de chegada, pareceriam escritas no mesmo instante. Se o
    relógio do Docker destoar do da máquina (a VM do Docker Desktop pode atrasar depois de a máquina dormir),
    vale a hora de chegada. O horário nunca volta no tempo nem passa da hora de chegada.
    """
    tolerance = timedelta(seconds=CLOCK_TOLERANCE_S)
    if written is None or not started_at - tolerance <= written <= now + tolerance:
        return max(now, last)
    return min(max(written, last), now)


def container_command(command: Any, task_id: str) -> list[str]:
    """DoR-3: texto roda como num terminal (`sh -c`); lista roda direto (imagens sem shell)."""
    if isinstance(command, str) and command.strip():
        parts = [command]
    elif isinstance(command, list) and command and all(isinstance(c, str) for c in command):
        parts = list(command)
    else:
        raise ValueError(t("docker.bad_command", task=task_id))
    if any("${secret:" in p for p in parts):
        raise ValueError(t("docker.secret_in_command", task=task_id))
    return ["sh", "-c", parts[0]] if isinstance(command, str) else parts


def container_task_json(task: dict[str, Any], attempt_rel: str) -> dict[str, Any]:
    """Reescreve os caminhos do task.json (máquina) para os caminhos dentro do contêiner."""
    out = dict(task)
    out["run_dir"] = RUN_DIR
    out["attempt_dir"] = attempt_rel
    code = dict(out.get("code") or {})
    if code.get("kind") == "module" and out.get("project_dir"):
        rel = Path(code["path"]).resolve().relative_to(Path(out["project_dir"]).resolve())
        code["path"] = str(PurePosixPath(PROJECT, *rel.parts))
        out["project_dir"] = PROJECT
    else:
        out["project_dir"] = None
    out["code"] = code or None
    return out


@dataclass
class _Live:
    container: Any
    cancelled: bool = False


class DockerExecutor:
    kind = "docker"

    def __init__(
        self,
        home: Path,
        memory: str = "1g",
        cpus: float = 1.0,
        keep_failed: bool = False,
        client_factory: Callable[[], Any] | None = None,
    ):
        self.home = home
        self.memory = memory
        self.cpus = cpus
        self.keep_failed = keep_failed
        self.home_id = home_label(home)
        self._client_factory = client_factory or _default_client
        self._client: Any = None
        self._client_lock = threading.Lock()
        self._live: dict[str, _Live] = {}
        self._health: tuple[float, ExecutorHealth] | None = None

    # ------------------------------------------------------------------ conexão e diagnóstico
    def client(self) -> Any:
        with self._client_lock:
            if self._client is None:
                client = self._client_factory()
                client.ping()
                self._client = client
            return self._client

    def _drop_client(self) -> None:
        with self._client_lock:
            self._client = None

    def _health_sync(self) -> ExecutorHealth:
        try:
            client = self.client()
            client.ping()
            v = client.version()
            return ExecutorHealth(
                "docker",
                "ready",
                t("docker.ready", version=v.get("Version"), os=v.get("Os")),
                {"server_version": v.get("Version"), "memory": self.memory, "cpus": self.cpus},
            )
        except Exception as e:  # noqa: BLE001 - qualquer falha vira diagnóstico do doctor
            self._drop_client()
            from pipeorc.doctor import docker_status

            # o ping acabou de falhar: só classifica, sem esperar o tempo limite de novo
            d = docker_status(ping=False, sdk_error=str(e))
            return ExecutorHealth("docker", d.status, d.message, d.data)

    async def health(self) -> ExecutorHealth:
        now = time.monotonic()
        if self._health is not None and now - self._health[0] < HEALTH_TTL_S:
            return self._health[1]
        h = await asyncio.to_thread(self._health_sync)
        self._health = (time.monotonic(), h)
        return h

    # ------------------------------------------------------------------ uma tentativa
    async def run(self, ctx: AttemptContext, on_log: OnLog) -> AttemptResult:
        loop = asyncio.get_running_loop()
        image = str(ctx.executor_spec.get("image") or "")
        try:
            client = await asyncio.to_thread(self.client)
        except Exception as e:  # noqa: BLE001
            self._drop_client()
            h = await self.health()
            return AttemptResult(EXIT_INFRA, error=h.message if h.status != "ready" else str(e))

        # 1. imagem (pull com progresso quando ausente)
        error = await self._ensure_image(client, image, ctx, on_log, loop)
        if error is not None:
            return AttemptResult(EXIT_INFRA, error=error)

        # 2. contêiner
        try:
            spec = self._container_spec(ctx, image)
        except ValueError as e:
            return AttemptResult(EXIT_INFRA, error=str(e))
        await on_log(t("docker.starting", name=spec["name"], image=image))
        try:
            container = await asyncio.to_thread(lambda: client.containers.create(**spec))
        except Exception as e:  # noqa: BLE001
            # o Docker pode terminar de criar depois que o cliente desistiu: não deixar o contêiner para trás
            await asyncio.to_thread(_remove_by_name, client, spec["name"])
            return AttemptResult(EXIT_INFRA, error=t("docker.create_failed", reason=_reason(e)))
        live = _Live(container)
        self._live[ctx.attempt_key] = live

        timed_out = False
        exit_code = EXIT_INFRA
        error_msg: str | None = None
        try:
            started_at = datetime.now()
            await asyncio.to_thread(container.start)
            pump = asyncio.create_task(self._pump_logs(container, on_log, loop, started_at))
            waiter = asyncio.create_task(asyncio.to_thread(container.wait))
            try:
                done, _ = await asyncio.wait({waiter}, timeout=ctx.timeout_s)
                if not done:
                    timed_out = True
                    await self._kill(container)
                status = await waiter
                exit_code = int(status.get("StatusCode", EXIT_INFRA))
            finally:
                try:
                    await asyncio.wait_for(pump, timeout=10)
                except TimeoutError:
                    pump.cancel()
            state = await asyncio.to_thread(_state, container)
            if state.get("OOMKilled") and not live.cancelled and not timed_out:
                error_msg = t("docker.oom", memory=self.memory)
        except Exception as e:  # noqa: BLE001 - Docker parado no meio do passo, por exemplo
            log.exception("falha no contêiner da tentativa %s", ctx.attempt_key)
            self._drop_client()
            error_msg = t("docker.lost", reason=_reason(e))
            exit_code = EXIT_INFRA
        finally:
            self._live.pop(ctx.attempt_key, None)
            failed = timed_out or exit_code != 0 or error_msg is not None
            if failed and self.keep_failed and not live.cancelled:
                await on_log(t("docker.kept", name=spec["name"]))
            else:
                await asyncio.to_thread(_remove, container)
        return AttemptResult(exit_code=exit_code, timed_out=timed_out, error=error_msg)

    async def cancel(self, attempt_key: str) -> None:
        live = self._live.get(attempt_key)
        if live is not None:
            live.cancelled = True
            await self._kill(live.container)

    # ------------------------------------------------------------------ limpeza
    def list_product_containers(self) -> list[Any]:
        """Contêineres desta instalação (qualquer estado)."""
        client = self.client()
        return list(
            client.containers.list(
                all=True, filters={"label": [f"{LABEL_MANAGED}=1", f"{LABEL_HOME}={self.home_id}"]}
            )
        )

    def remove_stale_running(self) -> int:
        """Na partida do servidor: contêineres ainda rodando são de um processo anterior que morreu."""
        removed = 0
        for c in self.list_product_containers():
            if c.status in ("running", "created", "restarting", "paused"):
                _remove(c)
                removed += 1
        return removed

    # ------------------------------------------------------------------ partes
    def _container_spec(self, ctx: AttemptContext, image: str) -> dict[str, Any]:
        task_path = ctx.workdir / "task.json"
        task = json.loads(task_path.read_text(encoding="utf-8"))
        attempt_rel = ctx.workdir.resolve().relative_to(ctx.run_dir.resolve()).as_posix()
        env: dict[str, str] = {
            "PIPEORC_RUN_ID": ctx.run_id,
            "PIPEORC_TASK_ID": ctx.task_id,
            "PIPEORC_WORKDIR": WORK,
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
        }
        env.update(ctx.env)
        volumes: dict[str, dict[str, str]] = {str(ctx.workdir.resolve()): {"bind": WORK, "mode": "rw"}}
        if ctx.task_type == "container":
            command = container_command((task.get("params") or {}).get("command"), ctx.task_id)
        else:
            command = ["python", "-u", "-m", "pipeorc.runner", WORK]
            env["PYTHONPATH"] = PKG_ROOT
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            package_dir = (package_parent() / "pipeorc").resolve()
            volumes[str(ctx.run_dir.resolve())] = {"bind": RUN_DIR, "mode": "ro"}
            volumes[str(package_dir)] = {"bind": f"{PKG_ROOT}/pipeorc", "mode": "ro"}
            if ctx.project_dir is not None:
                volumes[str(ctx.project_dir.resolve())] = {"bind": PROJECT, "mode": "ro"}
            # o task.json de dentro do contêiner usa os caminhos do contêiner
            (ctx.workdir / "task.host.json").write_text(
                json.dumps(task, ensure_ascii=False, indent=2), "utf-8"
            )
            task_path.write_text(
                json.dumps(container_task_json(task, attempt_rel), ensure_ascii=False, indent=2), "utf-8"
            )
        suffix = secrets.token_hex(2)  # evita colisão com um contêiner antigo de mesmo run/tarefa/tentativa
        name = f"pipeorc-{ctx.run_id[:8]}-{ctx.task_id}-{ctx.attempt}-{suffix}".replace("_", "-")
        return {
            "image": image,
            "command": command,
            "name": name,
            "working_dir": WORK,
            "environment": env,
            "volumes": volumes,
            "labels": {
                LABEL_MANAGED: "1",
                LABEL_HOME: self.home_id,
                LABEL_RUN: ctx.run_id,
                LABEL_TASK: ctx.task_id,
                LABEL_ATTEMPT: str(ctx.attempt),
            },
            "mem_limit": self.memory,
            "memswap_limit": self.memory,  # sem swap: o limite vale de verdade (S0-31)
            "nano_cpus": int(self.cpus * 1_000_000_000),
            "detach": True,
        }

    async def _ensure_image(
        self, client: Any, image: str, ctx: AttemptContext, on_log: OnLog, loop: asyncio.AbstractEventLoop
    ) -> str | None:
        import docker.errors

        try:
            await asyncio.to_thread(client.images.get, image)
            return None
        except docker.errors.ImageNotFound:
            pass
        except Exception as e:  # noqa: BLE001
            return t("docker.pull_failed", image=image, reason=_reason(e))

        await on_log(t("docker.pulling", image=image))
        started = time.monotonic()

        def emit(**payload: Any) -> None:
            if ctx.on_event is not None:
                ctx.on_event("pull.progress", image=image, **payload)

        def pull() -> None:
            from docker.utils import parse_repository_tag

            repo, tag = parse_repository_tag(image)
            layers: dict[str, tuple[int, int]] = {}
            last = 0.0
            for item in client.api.pull(repo, tag=tag or "latest", stream=True, decode=True):
                if "error" in item:
                    raise RuntimeError(item.get("error"))
                detail = item.get("progressDetail") or {}
                layer = item.get("id")
                if layer and detail.get("total") and item.get("status") == "Downloading":
                    layers[layer] = (int(detail.get("current", 0)), int(detail["total"]))
                elif layer and item.get("status") in ("Download complete", "Pull complete", "Already exists"):
                    total = layers.get(layer, (0, 0))[1]
                    layers[layer] = (total, total)
                now = time.monotonic()
                if now - last >= PULL_EVENT_INTERVAL_S:
                    last = now
                    current = sum(c for c, _ in layers.values())
                    total = sum(tt for _, tt in layers.values())
                    percent = int(100 * current / total) if total else None
                    emit(status="downloading", percent=percent, current=current, total=total)

        emit(status="started", percent=0)
        try:
            await asyncio.to_thread(pull)
        except Exception as e:  # noqa: BLE001
            emit(status="failed", error=_reason(e))
            return t("docker.pull_failed", image=image, reason=_reason(e))
        seconds = f"{time.monotonic() - started:.1f}".replace(".", ",")
        emit(status="done", percent=100)
        await on_log(t("docker.pulled", image=image, seconds=seconds))
        return None

    async def _pump_logs(
        self, container: Any, on_log: OnLog, loop: asyncio.AbstractEventLoop, started_at: datetime
    ) -> None:
        queue: asyncio.Queue[bytes | None] = asyncio.Queue()

        def put(item: bytes | None) -> None:
            try:
                loop.call_soon_threadsafe(queue.put_nowait, item)
            except RuntimeError:  # o loop já fechou (servidor encerrado): ninguém mais lê estes logs
                pass

        def reader() -> None:
            buf = b""
            try:
                for chunk in container.logs(
                    stream=True, follow=True, stdout=True, stderr=True, timestamps=True
                ):
                    buf += chunk
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        put(line)
            except Exception:  # noqa: BLE001 - contêiner removido ou Docker parado
                log.debug("leitura de logs interrompida", exc_info=True)
            finally:
                if buf:
                    put(buf)
                put(None)

        thread = threading.Thread(target=reader, name="pipeorc-docker-logs", daemon=True)
        thread.start()
        last = started_at
        while True:
            raw = await queue.get()
            if raw is None:
                break
            written, body = split_docker_timestamp(raw)
            last = line_time(written, started_at, last, datetime.now())
            await on_log(body.decode("utf-8", errors="replace").rstrip("\r"), ts=last)

    @staticmethod
    async def _kill(container: Any) -> None:
        def kill() -> None:
            try:
                container.kill()
            except Exception:  # noqa: BLE001 - já terminou
                pass

        await asyncio.to_thread(kill)


def _default_client() -> Any:
    import docker

    # criar e remover contêineres costuma levar menos de 1 s, mas o Docker Desktop às vezes engasga
    return docker.from_env(timeout=120, max_pool_size=32)


def _state(container: Any) -> dict[str, Any]:
    try:
        container.reload()
        return dict(container.attrs.get("State") or {})
    except Exception:  # noqa: BLE001
        return {}


def _remove(container: Any) -> None:
    try:
        container.remove(force=True)
    except Exception:  # noqa: BLE001 - já removido
        log.debug("contêiner já removido", exc_info=True)


def _remove_by_name(client: Any, name: str) -> None:
    try:
        client.containers.get(name).remove(force=True)
    except Exception:  # noqa: BLE001 - não foi criado
        pass


def _reason(e: BaseException) -> str:
    explanation = getattr(e, "explanation", None)
    text = str(explanation or e).strip()
    return text[:300] or type(e).__name__
