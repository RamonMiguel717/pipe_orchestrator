"""S1-04 — imagem ausente: pull automático com progresso publicado como evento e visível no --watch."""

from __future__ import annotations

import json

import pytest

from pipeorc.cli.main import _pull_line
from tests.docker.conftest import LogSink, make_ctx
from tests.integration.conftest import inline_pipeline, register_ir

SMALL = "busybox:1.36"


def _remove_image(docker_client, image: str) -> None:
    import docker.errors

    try:
        docker_client.images.remove(image, force=True)
    except docker.errors.ImageNotFound:
        pass


@pytest.mark.docker
async def test_missing_image_is_pulled_with_progress(tmp_path, executor, docker_client):
    _remove_image(docker_client, SMALL)
    events: list = []
    ctx = make_ctx(
        tmp_path,
        None,
        "baixar",
        image=SMALL,
        task_type="container",
        params={"command": "echo pronto"},
        events=events,
    )
    logs = LogSink()
    result = await executor.run(ctx, logs)
    assert result.ok, (result, logs.text)
    pulls = [p for kind, p in events if kind == "pull.progress"]
    statuses = [p["status"] for p in pulls]
    assert statuses[0] == "started" and statuses[-1] == "done", statuses
    assert all(p["image"] == SMALL for p in pulls)
    assert "Baixando a imagem busybox:1.36" in logs.text and "baixada em" in logs.text
    assert "pronto" in logs.lines
    assert docker_client.images.get(SMALL)


@pytest.mark.docker
async def test_pull_failure_is_clear(tmp_path, executor):
    events: list = []
    image = "pipeorc-teste/imagem-que-nao-existe:0"
    ctx = make_ctx(
        tmp_path, None, "x", image=image, task_type="container", params={"command": "true"}, events=events
    )
    result = await executor.run(ctx, LogSink())
    assert not result.ok
    assert result.error and result.error.startswith(f"não foi possível baixar a imagem {image}")
    assert [p["status"] for k, p in events if k == "pull.progress"][-1] == "failed"


@pytest.mark.docker
def test_pull_events_reach_sse_and_watch(tmp_path, client, docker_client):
    _remove_image(docker_client, SMALL)
    ir = inline_pipeline(
        "puxa",
        [
            (
                "so",
                "container",
                "",
                {"executor": {"kind": "docker", "image": SMALL}, "params": {"command": "echo ok"}},
            )
        ],
    )
    register_ir(client, ir)
    run_id = client.post("/runs", json={"pipeline": "puxa"}).json()["id"]
    kinds: list[str] = []
    pulls: list[dict] = []
    with client.stream(
        "GET", "/events", params={"run": run_id}, headers={"Last-Event-ID": "0"}, timeout=120
    ) as r:
        event = None
        for line in r.iter_lines():
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: ") and event:
                data = json.loads(line[6:])
                kinds.append(event)
                if event == "pull.progress":
                    pulls.append(data)
                if event == "run.state" and data["state"] in ("SUCCESS", "FAILED"):
                    break
    assert "pull.progress" in kinds
    assert pulls[0]["run_id"] == run_id and pulls[0]["task_id"] == "so"
    assert pulls[0]["status"] == "started" and pulls[-1]["status"] == "done"


def test_watch_lines_every_10_percent():
    seen: dict[str, int] = {}
    base = {"task_id": "t", "image": "img:1"}
    events = [
        {"status": "started"},
        *({"status": "downloading", "percent": p} for p in (None, 3, 12, 15, 27, 100)),
        {"status": "done"},
    ]
    lines = [_pull_line({**base, **e}, seen) for e in events]
    assert lines == [
        None,
        None,
        None,
        "baixando a imagem img:1: 12%",
        None,
        "baixando a imagem img:1: 27%",
        "baixando a imagem img:1: 100%",
        None,
    ]
    failed = _pull_line({**base, "status": "failed", "error": "sem rede"}, seen)
    assert failed == "falha ao baixar a imagem img:1: sem rede"
