"""Executor Docker com cliente falso: pull, montagens, env, limpeza e OOM sem precisar de Docker."""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import docker.errors
import pytest

from pipeorc.doctor import DockerStatus
from pipeorc.server.executors import docker as docker_mod
from pipeorc.server.executors.docker import DockerExecutor, line_time, split_docker_timestamp
from tests.docker.conftest import LogSink, make_ctx


class FakeContainer:
    def __init__(self, spec: dict[str, Any], *, code: int = 0, chunks: list[bytes] | None = None, oom=False):
        self.spec = spec
        self.name = spec["name"]
        self.labels = spec["labels"]
        self.status = "created"
        self.code = code
        self.chunks = chunks if chunks is not None else [b"ola\n"]
        self.oom = oom
        self.removed = False
        self.killed = False
        self.attrs: dict[str, Any] = {}

    def start(self):
        self.status = "running"

    def logs(self, **kwargs):
        assert kwargs == {"stream": True, "follow": True, "stdout": True, "stderr": True, "timestamps": True}
        for chunk in self.chunks:
            yield chunk() if callable(chunk) else chunk

    def wait(self):
        self.status = "exited"
        return {"StatusCode": self.code}

    def kill(self):
        self.killed = True

    def reload(self):
        self.attrs = {"State": {"OOMKilled": self.oom}}

    def remove(self, force=False):
        assert force
        self.removed = True


class FakeApi:
    def __init__(self, stream: list[dict[str, Any]]):
        self.stream = stream
        self.pulled: list[tuple[str, str]] = []

    def pull(self, repo, tag=None, stream=False, decode=False):
        assert stream and decode
        self.pulled.append((repo, tag))
        yield from self.stream


class FakeImages:
    def __init__(self, present: set[str]):
        self.present = present

    def get(self, image):
        if image not in self.present:
            raise docker.errors.ImageNotFound("ausente")
        return image


class FakeContainers:
    def __init__(self, client: FakeClient):
        self.client = client
        self.created: list[FakeContainer] = []

    def create(self, **spec):
        if self.client.create_error:
            raise self.client.create_error
        c = FakeContainer(spec, **self.client.container_opts)
        self.created.append(c)
        return c

    def get(self, name):
        for c in self.created:
            if c.name == name:
                return c
        raise docker.errors.NotFound("não existe")

    def list(self, all=False, filters=None):
        return [c for c in self.created if not c.removed]


class FakeClient:
    def __init__(self, present=("python:3.12-slim",), pull_stream=None, **container_opts):
        self.images = FakeImages(set(present))
        self.api = FakeApi(pull_stream or [])
        self.containers = FakeContainers(self)
        self.container_opts = container_opts
        self.create_error: Exception | None = None

    def ping(self):
        return True

    def version(self):
        return {"Version": "29.0.0", "Os": "linux"}


def make_executor(tmp_path, client: FakeClient, **kw) -> DockerExecutor:
    return DockerExecutor(tmp_path / "home", client_factory=lambda: client, **kw)


async def test_spec_mounts_env_labels_and_limits(tmp_path, monkeypatch):
    monkeypatch.setenv("PIPEORC_SEGREDO_DO_SERVIDOR", "nao-vaza")
    client = FakeClient()
    ex = make_executor(tmp_path, client, memory="512m", cpus=1.5)
    ctx = make_ctx(tmp_path, "def f():\n    return 1\n", "f", env={"A": "1", "PIPEORC_SECRET_X": "s"})
    logs = LogSink()
    result = await ex.run(ctx, logs)
    assert result.ok
    (c,) = client.containers.created
    spec = c.spec
    assert spec["command"] == ["python", "-u", "-m", "pipeorc.runner", "/work"]
    assert spec["working_dir"] == "/work"
    binds = {v["bind"]: v["mode"] for v in spec["volumes"].values()}
    assert binds == {"/work": "rw", "/pipeorc/run": "ro", "/opt/pipeorc/pipeorc": "ro"}
    env = spec["environment"]
    assert env["A"] == "1" and env["PIPEORC_SECRET_X"] == "s" and env["PYTHONPATH"] == "/opt/pipeorc"
    assert "PIPEORC_SEGREDO_DO_SERVIDOR" not in env and "PATH" not in env
    assert spec["labels"]["pipeorc.run"] == "testrun0" and spec["labels"]["pipeorc.task"] == "f"
    assert (spec["mem_limit"], spec["memswap_limit"], spec["nano_cpus"]) == ("512m", "512m", 1_500_000_000)
    assert c.removed, "removido ao fim"
    task = json.loads((ctx.workdir / "task.json").read_text(encoding="utf-8"))
    assert task["run_dir"] == "/pipeorc/run" and task["attempt_dir"] == "f/attempt-1"
    assert json.loads((ctx.workdir / "task.host.json").read_text(encoding="utf-8"))["run_dir"] == str(
        ctx.run_dir
    )
    assert logs.lines == [logs.lines[0], "ola"] and logs.lines[0].startswith(
        "Iniciando o contêiner pipeorc-testrun0-f-1-"
    )


async def test_container_type_spec(tmp_path):
    client = FakeClient(present=("alpine:3.20",))
    ex = make_executor(tmp_path, client)
    ctx = make_ctx(
        tmp_path, None, "c", image="alpine:3.20", task_type="container", params={"command": "echo a | wc"}
    )
    assert (await ex.run(ctx, LogSink())).ok
    spec = client.containers.created[0].spec
    assert spec["command"] == ["sh", "-c", "echo a | wc"]
    assert [v["bind"] for v in spec["volumes"].values()] == ["/work"]
    assert "PYTHONPATH" not in spec["environment"]


async def test_bad_container_command_never_creates(tmp_path):
    client = FakeClient(present=("alpine:3.20",))
    ex = make_executor(tmp_path, client)
    ctx = make_ctx(
        tmp_path, None, "c", image="alpine:3.20", task_type="container", params={"command": "x ${secret:S}"}
    )
    result = await ex.run(ctx, LogSink())
    assert not result.ok and "segredos chegam só por variável" in (result.error or "")
    assert client.containers.created == []


async def test_lines_split_across_chunks(tmp_path):
    client = FakeClient(chunks=[b"ab", b"c\r\nde", b"f\n", "ação\n".encode(), b"sem-fim"])
    logs = LogSink()
    assert (await make_executor(tmp_path, client).run(make_ctx(tmp_path, "def f(): pass\n", "f"), logs)).ok
    assert logs.lines[1:] == ["abc", "def", "ação", "sem-fim"]


def _docker_ts(moment: datetime) -> bytes:
    """Horário como o Docker escreve em `logs(timestamps=True)`: UTC, nanossegundos."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f").encode() + b"123Z"


async def test_burst_lines_keep_the_time_they_were_written(tmp_path):
    """S1-05: linhas escritas antes de o leitor de logs conectar chegam juntas, com o horário de escrita."""

    def burst() -> bytes:
        written = datetime.now()
        time.sleep(0.4)  # as duas linhas só chegam 0,4 s depois de a primeira ser escrita
        later = written + timedelta(seconds=0.25)
        return _docker_ts(written) + b" linha 0\n" + _docker_ts(later) + b" linha 1\n"

    client = FakeClient(chunks=[burst])
    logs = LogSink()
    assert (await make_executor(tmp_path, client).run(make_ctx(tmp_path, "def f(): pass\n", "f"), logs)).ok
    assert logs.lines[1:] == ["linha 0", "linha 1"]
    assert logs.stamps[2] - logs.stamps[1] == pytest.approx(0.25, abs=0.002)


def test_split_docker_timestamp():
    when, body = split_docker_timestamp(b"2026-12-06T14:47:31.123456789Z ola mundo")
    assert body == b"ola mundo"
    assert when == datetime(2026, 12, 6, 14, 47, 31, 123456, tzinfo=UTC).astimezone().replace(tzinfo=None)
    assert split_docker_timestamp(b"2026-12-06T14:47:31Z ")[1] == b""
    assert split_docker_timestamp(b"sem horario") == (None, b"sem horario")
    assert split_docker_timestamp(b"2026-13-99T00:00:00Z x") == (None, b"2026-13-99T00:00:00Z x")


def test_line_time_falls_back_when_docker_clock_is_off():
    start = datetime(2026, 12, 6, 11, 0, 0)
    now = start + timedelta(seconds=5)
    second = timedelta(seconds=1)
    assert line_time(start + second, start, start, now) == start + second, (
        "relógios coerentes: hora de escrita"
    )
    assert line_time(start - timedelta(minutes=1), start, start, now) == now, (
        "Docker atrasado: hora de chegada"
    )
    assert line_time(now + timedelta(minutes=1), start, start, now) == now, (
        "Docker adiantado: hora de chegada"
    )
    assert line_time(None, start, start, now) == now
    assert line_time(start + 2 * second, start, start + 3 * second, now) == start + 3 * second, "não volta"
    assert line_time(now + second, start, start, now) == now, "não passa da chegada"
    assert line_time(start - second, start, start, now) == start, "não fica antes do início do contêiner"


async def test_pull_progress_events(tmp_path, monkeypatch):
    monkeypatch.setattr(docker_mod, "PULL_EVENT_INTERVAL_S", 0)
    stream = [
        {"status": "Pulling from library/busybox", "id": "1.36"},
        {"status": "Downloading", "id": "l1", "progressDetail": {"current": 50, "total": 200}},
        {"status": "Downloading", "id": "l2", "progressDetail": {"current": 0, "total": 200}},
        {"status": "Download complete", "id": "l1"},
        {"status": "Pull complete", "id": "l2"},
    ]
    client = FakeClient(present=(), pull_stream=stream)
    events: list = []
    logs = LogSink()
    ctx = make_ctx(
        tmp_path,
        None,
        "c",
        image="busybox:1.36",
        task_type="container",
        params={"command": "true"},
        events=events,
    )
    assert (await make_executor(tmp_path, client).run(ctx, logs)).ok
    assert client.api.pulled == [("busybox", "1.36")]
    progress = [p for k, p in events if k == "pull.progress"]
    assert [p["status"] for p in progress][0] == "started" and progress[-1]["status"] == "done"
    percents = [p["percent"] for p in progress if p["status"] == "downloading"]
    assert percents[:3] == [None, 25, 12] and percents[-1] == 100
    assert logs.lines[0] == "Baixando a imagem busybox:1.36..."
    assert logs.lines[1].startswith("Imagem busybox:1.36 baixada em ") and logs.lines[1].endswith(" s.")


async def test_pull_error(tmp_path):
    client = FakeClient(present=(), pull_stream=[{"error": "manifest unknown"}])
    events: list = []
    ctx = make_ctx(
        tmp_path, None, "c", image="x/y:1", task_type="container", params={"command": "true"}, events=events
    )
    result = await make_executor(tmp_path, client).run(ctx, LogSink())
    assert result.error == "não foi possível baixar a imagem x/y:1: manifest unknown"
    assert events[-1][1]["status"] == "failed"


async def test_create_failure_removes_late_container(tmp_path):
    client = FakeClient()
    client.create_error = TimeoutError("Read timed out")
    leftover = FakeContainer({"name": "x", "labels": {}})
    ex = make_executor(tmp_path, client)

    original = client.containers.get

    def get(name):
        leftover.name = name
        return leftover

    client.containers.get = get  # type: ignore[method-assign]
    result = await ex.run(make_ctx(tmp_path, "def f(): pass\n", "f"), LogSink())
    assert result.error == "não foi possível criar o contêiner: Read timed out"
    assert leftover.removed
    assert original


async def test_oom_and_keep_failed(tmp_path):
    client = FakeClient(code=137, oom=True)
    ex = make_executor(tmp_path, client, memory="128m", keep_failed=True)
    logs = LogSink()
    result = await ex.run(make_ctx(tmp_path, "def f(): pass\n", "f"), logs)
    assert result.error == "o contêiner excedeu o limite de memória (128m) e foi encerrado"
    assert not client.containers.created[0].removed
    assert logs.lines[-1].startswith("Contêiner mantido para depuração: pipeorc-testrun0-f-1-")


async def test_unreachable_docker_uses_doctor_message(tmp_path, monkeypatch):
    def boom():
        raise ConnectionError("pipe ausente")

    seen: list[dict] = []

    def fake_status(**kw):
        seen.append(kw)
        return DockerStatus("not_running", "Docker parado.", {})

    monkeypatch.setattr("pipeorc.doctor.docker_status", fake_status)
    ex = DockerExecutor(tmp_path / "home", client_factory=boom)
    health = await ex.health()
    assert (health.status, health.message) == ("not_running", "Docker parado.")
    # o ping já falhou: o diagnóstico só classifica, sem esperar o tempo limite de novo
    assert seen[0] == {"ping": False, "sdk_error": "pipe ausente"}
    result = await ex.run(make_ctx(tmp_path, "def f(): pass\n", "f"), LogSink())
    assert result.error == "Docker parado." and not result.ok


async def test_health_ready_is_cached(tmp_path):
    calls = []

    def factory():
        calls.append(1)
        return FakeClient()

    ex = DockerExecutor(tmp_path / "home", client_factory=factory)
    first = await ex.health()
    second = await ex.health()
    assert first is second and first.status == "ready" and first.data["memory"] == "1g"
    assert calls == [1]


async def test_cancel_kills_and_marks(tmp_path):
    client = FakeClient()
    ex = make_executor(tmp_path, client)
    c = FakeContainer({"name": "n", "labels": {}})
    ex._live["k"] = docker_mod._Live(c)
    await ex.cancel("k")
    assert c.killed and ex._live["k"].cancelled


def test_remove_stale_running(tmp_path):
    client = FakeClient()
    ex = make_executor(tmp_path, client)
    running = FakeContainer({"name": "a", "labels": {}})
    running.status = "running"
    exited = FakeContainer({"name": "b", "labels": {}})
    exited.status = "exited"
    client.containers.created = [running, exited]
    assert ex.remove_stale_running() == 1
    assert running.removed and not exited.removed


def test_config_roundtrip(tmp_path):
    from pipeorc.config import Settings, load_settings, write_config

    s = Settings(home=tmp_path)
    s.docker_memory, s.docker_cpus, s.docker_keep_failed_containers = "2g", 2.0, True
    write_config(s)
    loaded = load_settings(tmp_path)
    assert (loaded.docker_memory, loaded.docker_cpus, loaded.docker_keep_failed_containers) == (
        "2g",
        2.0,
        True,
    )
    assert os.path.exists(s.config_path)


@pytest.mark.parametrize(
    ("status", "server_alive", "expected"),
    [("exited", True, True), ("running", True, False), ("running", False, True)],
)
def test_orphan_rule(monkeypatch, tmp_path, status, server_alive, expected):
    from pipeorc import doctor

    c = doctor.ProductContainer("id", "n", status, "r", "t")
    monkeypatch.setattr(doctor, "product_containers", lambda home: [c])
    assert (doctor.orphan_containers(tmp_path, server_alive) == [c]) is expected
